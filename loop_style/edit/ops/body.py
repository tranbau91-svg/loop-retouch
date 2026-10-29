"""Chỉnh dáng cơ thể: thon eo, thon thân và kéo dài chân.

THAO TÁC HÌNH HỌC – mặc định tắt. AI: Pose Landmarker (khớp + mặt nạ từng người). Biến dạng: trường dịch chuyển giải
tích + remap (vision/warp.py), giới hạn biên độ, chống gập ảnh, tự giảm biên độ và cảnh báo khi cạnh người có người khác
hoặc nền có đường thẳng (LSD) – những chỗ dễ lộ dấu chỉnh.
"""
from __future__ import annotations

import cv2
import numpy as np

from ...engine import _pchip
from ...vision import body as B
from ...vision.inpaint import inpaint, lama_available
from ...vision.warp import Field, Squeeze, VerticalMap, apply_field, make_safe
from .base import Operation, OpError, Param

MAX_WAIST, MAX_BODY, MAX_LEGS = 0.6, 0.35, 0.08   # eo ≈ −12%, thân ≈ −7% ở mức 100


def people_cached(rgb: np.ndarray, ctx) -> list[B.Person]:
    if ctx is None:
        return B.detect_people(rgb)
    small = cv2.resize(cv2.cvtColor(np.ascontiguousarray(rgb, dtype=np.float32), cv2.COLOR_RGB2GRAY), (32, 32),
                       interpolation=cv2.INTER_AREA)
    key = (rgb.shape[:2], ((small * 12).astype(np.uint8)).tobytes())
    cache = ctx.shared.setdefault("people", {})
    if key not in cache:
        if len(cache) > 8:
            cache.clear()
        cache[key] = B.detect_people(rgb)
    return cache[key]


def _bell(y, c, s):
    return np.exp(-0.5 * ((y - c) / s) ** 2)


def _plateau(y, a, b, r):
    up = np.clip((y - (a - r)) / r, 0, 1)
    down = np.clip(((b + r) - y) / r, 0, 1)
    return (0.5 - 0.5 * np.cos(np.pi * up)) * (0.5 - 0.5 * np.cos(np.pi * down))


def warp_with_bg_repair(img: np.ndarray, f: Field, person_mask_small: np.ndarray) -> np.ndarray:
    """Biến dạng chỉ áp lên người; nền trong vùng tác động lấy từ ảnh đã xoá người bằng LaMa (không bị co/cong).
    Ngoài ROI và nơi biến dạng = 0 kết quả trùng ảnh gốc."""
    h, w = img.shape[:2]
    side = max(h, w)
    x0, y0, x1, y1 = f.roi_px(w, h)
    warped = apply_field(img, f)
    m0 = (cv2.resize(person_mask_small, (w, h), interpolation=cv2.INTER_LINEAR) > 0.5).astype(np.float32)
    m1 = apply_field(np.repeat(m0[..., None], 3, axis=2), f)[..., 0]
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * max(1, int(0.006 * side)) + 1,) * 2)
    # xoá TOÀN BỘ người để mép vùng lấp đều là nền (nếu chỉ xoá dải eo, màu áo ở trên/dưới sẽ lan vào nền)
    hole = cv2.dilate(m0, k)
    bg = inpaint(img, hole, "lama")
    alpha = cv2.GaussianBlur(cv2.dilate(m1, np.ones((3, 3), np.uint8)), (0, 0), max(1.0, 0.0015 * side))[..., None]
    out = warped.copy()
    out[y0:y1, x0:x1] = warped[y0:y1, x0:x1] * alpha[y0:y1, x0:x1] + bg[y0:y1, x0:x1] * (1 - alpha[y0:y1, x0:x1])
    return out


def body_fields(rgb, people, target_idx, p, notes) -> list[Field]:
    h, w = rgb.shape[:2]
    W = float(w)
    fields = []
    for ti in target_idx:
        person = people[ti]
        pts, vis = person.px(w, h), person.vis
        if min(vis[[B.L_SH, B.R_SH, B.L_HIP, B.R_HIP]]) < 0.5:
            notes.append(f"Người {ti + 1}: không thấy rõ vai/hông – bỏ qua chỉnh thân.")
            continue
        sh = (pts[B.L_SH] + pts[B.R_SH]) / 2
        hip = (pts[B.L_HIP] + pts[B.R_HIP]) / 2
        T = float(hip[1] - sh[1])
        if T < 0.05 * h:
            notes.append(f"Người {ti + 1}: tư thế không phù hợp (nằm/cúi) – bỏ qua chỉnh thân.")
            continue
        ys = np.linspace(sh[1] - 0.05 * T, hip[1] + 0.4 * T, 64).astype(np.float32)
        t = (ys - sh[1]) / T
        cx = sh[0] + (hip[0] - sh[0]) * t
        sh_half = float(np.linalg.norm(pts[B.L_SH] - pts[B.R_SH])) / 2
        hip_half = float(np.linalg.norm(pts[B.L_HIP] - pts[B.R_HIP])) / 2
        m = person.mask_at(w, h) > 0.5
        half = np.zeros_like(ys)
        for i, (y, c) in enumerate(zip(ys, cx)):
            yi, ci = int(np.clip(y, 0, h - 1)), int(np.clip(c, 0, w - 1))
            row = m[yi]
            if not row[ci]:
                half[i] = np.nan
                continue
            rev, fwd = row[ci::-1], row[ci:]
            nl = int(np.argmin(rev)) if not rev.all() else len(rev)     # số pixel người liên tiếp về bên trái
            nr = int(np.argmin(fwd)) if not fwd.all() else len(fwd)
            half[i] = max(nl, nr)
        fallback = np.interp(t, [0, 1], [sh_half, max(hip_half * 1.6, sh_half * 0.8)])
        half = np.where(np.isnan(half), fallback, half)
        half = np.minimum(half, 1.3 * max(sh_half, hip_half * 1.6))     # váy rộng không kéo cửa sổ ra quá xa
        half = np.convolve(np.pad(half, 3, mode="edge"), np.ones(7) / 7, mode="valid")
        hw = 1.8 * half
        aw, ab = p["waist"] / 100.0 * MAX_WAIST, p["body"] / 100.0 * MAX_BODY
        # bảo vệ: người khác chạm cửa sổ tác động / đường thẳng nền
        win = np.zeros((h, w), np.uint8)
        poly_l = np.stack([cx - hw, ys], 1)
        poly_r = np.stack([cx + hw, ys], 1)[::-1]
        cv2.fillPoly(win, [np.vstack([poly_l, poly_r]).round().astype(np.int32)], 1)
        win = win.astype(bool)
        factor = 1.0
        for oi, other in enumerate(people):
            if oi != ti and (other.mask_at(w, h)[win] > 0.5).mean() > 0.03:
                factor *= 0.5
                notes.append(f"Người {ti + 1}: có người khác sát bên – đã giảm 50% biên độ để không méo người bên cạnh.")
                break
        if p["protect_lines"]:
            lines = B.straight_lines(rgb, 0.25 * T)
            bad = 0
            for x0, y0, x1, y1 in lines:
                xm, ym = int(np.clip((x0 + x1) / 2, 0, w - 1)), int(np.clip((y0 + y1) / 2, 0, h - 1))
                if win[ym, xm] and not m[ym, xm]:
                    bad += 1
            if bad >= 2:
                factor *= 0.6
                notes.append(f"Người {ti + 1}: nền có {bad} đường thẳng gần người – đã giảm 40% biên độ để hạn chế cong nền.")
        ks = []
        if aw:
            wt = _bell(ys, sh[1] + 0.72 * T, 0.2 * T)
            ks.append(Squeeze(ys / W, cx / W, hw / W, wt.astype(np.float32), aw * factor))
        if ab:
            wt = _plateau(ys, sh[1] + 0.12 * T, hip[1] + 0.15 * T, 0.12 * T)
            ks.append(Squeeze(ys / W, cx / W, hw / W, wt.astype(np.float32), ab * factor))
        if not ks:
            continue
        x0 = float(np.min(cx - hw)) / w
        x1 = float(np.max(cx + hw)) / w
        f = Field(ks, roi=(max(0, x0), max(0, ys[0] / h), min(1, x1), min(1, ys[-1] / h)))
        f.person = ti
        fields.append(make_safe(f, w, h))
    return fields


class BodyOp(Operation):
    key = "body"
    label = "Dáng cơ thể"
    geometric = True
    PARAMS = (
        Param("waist", "Thon eo", 0.0, 0.0, 100.0, section="Dáng cơ thể (biến dạng – dùng nhẹ tay)"),
        Param("body", "Thon thân / hông", 0.0, 0.0, 100.0, section="Dáng cơ thể (biến dạng – dùng nhẹ tay)"),
        Param("person", "Áp dụng cho", "largest", kind="choice", choices=("largest", "all"), section="Người",
              analysis=True),
        Param("protect_lines", "Bảo vệ nền có đường thẳng / người bên cạnh", True, kind="bool", section="Người",
              analysis=True),
        Param("repair_bg", "Sửa nền bằng AI (LaMa) thay vì co giãn nền", True, kind="bool", section="Người",
              tip="Nền quanh người không bị cong; cần mô hình LaMa, chậm hơn"),
    )

    def is_identity(self, p):
        return p["waist"] == 0 and p["body"] == 0

    def analysis_key(self, p):
        return tuple(sorted(p.items()))

    def analyze(self, rgb, p, ctx):
        if not B.pose_available():
            raise OpError("Thiếu mô hình Pose Landmarker (pose_landmarker_heavy.task).")
        people = people_cached(rgb, ctx)
        if not people:
            raise OpError("Không tìm thấy người trong ảnh.")
        idx = [0] if p["person"] == "largest" else list(range(len(people)))
        notes: list[str] = []
        fields = body_fields(rgb, people, idx, p, notes)
        if not fields:
            raise OpError(notes[0] if notes else "Không chỉnh được dáng cơ thể cho ảnh này.")
        masks = [people[f.person].mask for f in fields]
        return {"fields": fields, "notes": notes, "people": len(people), "masks": masks}

    def apply(self, rgb, p, state):
        out = rgb
        repair = p["repair_bg"] and lama_available()
        for f, m in zip(state["fields"], state.get("masks", [None] * len(state["fields"]))):
            out = warp_with_bg_repair(out, f, m) if repair and m is not None else apply_field(out, f)
        return out if out is not rgb else np.array(rgb, dtype=np.float32)

    def describe(self, p, state):
        lines = super().describe(p, state)
        if lines and state:
            if p["repair_bg"]:
                lines.append("  Nền quanh người: " + ("sửa bằng LaMa (AI)" if lama_available()
                                                      else "co giãn (chưa có mô hình LaMa)"))
            lines += ["  ⚠ " + n for n in state["notes"]]
            if any(f.scale < 1 for f in state["fields"]):
                lines.append("  ⚠ Đã tự giảm biên độ để tránh gập/méo ảnh.")
        return lines


def legs_field(rgb, people, p, notes) -> Field:
    h, w = rgb.shape[:2]
    person = people[0]
    pts, vis = person.px(w, h), person.vis
    if min(vis[[B.L_HIP, B.R_HIP]]) < 0.5:
        raise OpError("Không thấy rõ hông – không kéo chân được.")
    hip_y = float((pts[B.L_HIP][1] + pts[B.R_HIP][1]) / 2)
    ank_vis = min(vis[[B.L_ANK, B.R_ANK]]) >= 0.5
    ank_y = float((pts[B.L_ANK][1] + pts[B.R_ANK][1]) / 2) if ank_vis else float(h)
    leg = ank_y - hip_y
    if leg < 0.1 * h:
        raise OpError("Chân trong ảnh quá ngắn hoặc bị che – không kéo chân được.")
    delta = p["legs"] / 100.0 * MAX_LEGS * leg
    y0 = hip_y - 0.06 * leg
    feet = [pts[i][1] for i in B.FEET if vis[i] >= 0.3]
    foot_bottom = (max(feet) if feet else ank_y + 0.06 * leg) + 0.015 * h
    if ank_vis and foot_bottom < h - 4:
        floor = h - foot_bottom
        if floor < 2.5 * delta:
            delta = floor / 2.5
            notes.append("Phía dưới bàn chân còn ít nền – đã giảm mức kéo chân để không ép bàn chân.")
        src = np.array([0, y0, ank_y, foot_bottom, h], np.float64)
        dst = np.array([0, y0, ank_y + delta, foot_bottom + delta, h], np.float64)
    else:
        if not p.get("allow_crop"):
            raise OpError("Không thấy bàn chân (bị che hoặc ngoài khung): kéo chân sẽ đẩy phần đáy ảnh (logo, chữ ký…) "
                          "ra ngoài khung. Bật “Cho phép đẩy mép dưới ra khỏi khung” nếu chấp nhận.")
        notes.append("Bàn chân nằm ngoài khung/sát mép dưới – phần dưới cùng của ảnh bị đẩy ra ngoài khung "
                     f"(~{delta / h * 100:.1f}% chiều cao).")
        src = np.array([0, y0, h], np.float64)
        dst = np.array([0, y0, h + delta], np.float64)
    hips = [float((o.pts[B.L_HIP][1] + o.pts[B.R_HIP][1]) / 2 * h) for o in people[1:]
            if min(o.vis[[B.L_HIP, B.R_HIP]]) >= 0.5]
    if any(abs(y - hip_y) > 0.08 * h for y in hips):
        notes.append("Ảnh có người khác đứng ở độ cao khác – họ cũng bị kéo giãn theo chiều dọc.")
    ys_src = np.linspace(0, h, 512)
    fwd = _pchip(src, dst, ys_src)
    fwd = np.maximum.accumulate(fwd)
    y_out = np.linspace(0, h, 512)
    back = np.interp(y_out, fwd, ys_src)
    dy = (back - y_out) / h
    dy[y_out < y0] = 0.0
    return Field([VerticalMap((y_out / h).astype(np.float32), dy.astype(np.float32))],
                 roi=(0.0, max(0.0, y0 / h - 0.01), 1.0, 1.0))


class LegsOp(Operation):
    key = "legs"
    label = "Kéo dài chân"
    geometric = True
    PARAMS = (Param("legs", "Kéo dài chân", 0.0, 0.0, 100.0, section="Chân (biến dạng – tối đa 8% chiều dài chân)"),
              Param("allow_crop", "Cho phép đẩy mép dưới ra khỏi khung (khi không thấy bàn chân)", False, kind="bool",
                    section="Chân (biến dạng – tối đa 8% chiều dài chân)", analysis=True))

    def is_identity(self, p):
        return p["legs"] == 0

    def analysis_key(self, p):
        return tuple(sorted(p.items()))

    def analyze(self, rgb, p, ctx):
        if not B.pose_available():
            raise OpError("Thiếu mô hình Pose Landmarker (pose_landmarker_heavy.task).")
        people = people_cached(rgb, ctx)
        if not people:
            raise OpError("Không tìm thấy người trong ảnh.")
        notes: list[str] = []
        f = legs_field(rgb, people, p, notes)
        h, w = rgb.shape[:2]
        return {"field": make_safe(f, w, h), "notes": notes}

    def apply(self, rgb, p, state):
        return apply_field(rgb, state["field"])

    def describe(self, p, state):
        lines = super().describe(p, state)
        if lines and state:
            lines += ["  ⚠ " + n for n in state["notes"]]
        return lines
