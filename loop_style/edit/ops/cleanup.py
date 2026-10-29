"""Xoá vật thừa bằng cọ và xoá tóc con / tóc bay.

- Cọ: người dùng tô vùng cần xoá trên ảnh xem trước; nét cọ lưu bằng toạ độ chuẩn hoá + bán kính theo bề rộng ảnh
  (nằm trong tham số -> Undo/Redo, lưu phiên, xuất cả bộ đều dùng được). Lấp bằng LaMa (AI) hoặc Telea.
- Tóc con: mặt nạ tóc từ Selfie Multiclass (AI); sợi mảnh nằm ngoài khối tóc chính trên nền được tìm bằng phép
  top-hat/black-hat (xử lý ảnh truyền thống) rồi lấp bằng Telea (đủ tốt cho sợi mảnh).
"""
from __future__ import annotations

import cv2
import numpy as np

from ...vision import body as B
from ...vision.inpaint import choose_method, inpaint, lama_available
from .base import Operation, OpError, Param

MAX_STROKES = 200


def strokes_mask(strokes: list, w: int, h: int) -> np.ndarray:
    m = np.zeros((h, w), np.uint8)
    for st in strokes:
        pts = np.asarray(st["pts"], np.float32) * np.array([w, h], np.float32)
        r = max(1, int(round(st["r"] * w)))
        if len(pts) == 1:
            cv2.circle(m, tuple(int(v) for v in pts[0].round()), r, 1, -1, lineType=cv2.LINE_AA)
        else:
            cv2.polylines(m, [pts.round().astype(np.int32)], False, 1, thickness=2 * r, lineType=cv2.LINE_AA)
            for p in (pts[0], pts[-1]):
                cv2.circle(m, tuple(int(v) for v in p.round()), r, 1, -1, lineType=cv2.LINE_AA)
    return m.astype(np.float32)


def validate_strokes(v) -> list:
    if not isinstance(v, (list, tuple)):
        raise OpError("Nét cọ không hợp lệ.")
    out = []
    for st in list(v)[:MAX_STROKES]:
        try:
            pts = [[float(min(1.0, max(0.0, x))), float(min(1.0, max(0.0, y)))] for x, y in st["pts"]][:2000]
            r = float(min(0.2, max(0.0005, st["r"])))
        except (KeyError, TypeError, ValueError) as e:
            raise OpError("Nét cọ không hợp lệ.") from e
        if pts:
            out.append({"pts": pts, "r": r})
    return out


class CleanupOp(Operation):
    key = "cleanup"
    label = "Xoá vật thừa (cọ)"
    PARAMS = (
        Param("strokes", "Nét cọ", [], kind="hidden"),
        Param("method", "Cách lấp", "auto", kind="choice", choices=("auto", "lama", "opencv"), section="Xoá vật thừa",
              tip="auto: LaMa (AI) cho vùng lớn, Telea cho vùng mảnh"),
    )

    def validate(self, values):
        out = super().validate({k: v for k, v in (values or {}).items() if k != "strokes"})
        out["strokes"] = validate_strokes((values or {}).get("strokes", []))
        return out

    def is_identity(self, p):
        return not p["strokes"]

    def apply(self, rgb, p, state):
        h, w = rgb.shape[:2]
        return inpaint(rgb, strokes_mask(p["strokes"], w, h), p["method"])

    def describe(self, p, state):
        if not p["strokes"]:
            return []
        h = 1000
        meth = choose_method(strokes_mask(p["strokes"], h, h), p["method"])
        return [f"{self.label}: {len(p['strokes'])} nét · lấp bằng {'LaMa (AI)' if meth == 'lama' else 'OpenCV Telea'}"]


WORK_SIDE = 2048


def flyaway_mask(rgb: np.ndarray, seg: dict, k: float) -> np.ndarray:
    """Sợi tóc mảnh tách khỏi khối tóc chính, nằm trên nền (không phải trên da/quần áo).
    Dò ở độ phân giải làm việc ≤ WORK_SIDE (phép hình thái kernel lớn trên ảnh 24 MP rất chậm), rồi phóng mặt nạ."""
    H, W = rgb.shape[:2]
    s = min(1.0, WORK_SIDE / max(H, W))
    if s < 1:
        small = cv2.resize(rgb, (max(1, round(W * s)), max(1, round(H * s))), interpolation=cv2.INTER_AREA)
        m = _flyaway_mask(small, seg, k)
        return (cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR) > 0.15).astype(np.float32)
    return _flyaway_mask(rgb, seg, k)


def _flyaway_mask(rgb: np.ndarray, seg: dict, k: float) -> np.ndarray:
    h, w = rgb.shape[:2]
    side = max(h, w)

    def up(m):
        return cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)

    hair = up(seg["hair"])
    bg = up(seg["background"])
    r_main = max(2, int(0.006 * side))
    ell = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))  # noqa: E731
    main = cv2.morphologyEx((hair > 0.5).astype(np.uint8), cv2.MORPH_OPEN, ell(r_main))
    main = cv2.morphologyEx(main, cv2.MORPH_CLOSE, ell(r_main))
    near = cv2.dilate(main, ell(max(3, int(0.09 * side)))) & (1 - cv2.dilate(main, ell(max(1, int(0.002 * side)))))
    zone = near.astype(bool) & (bg > 0.4)
    gray = cv2.cvtColor(np.ascontiguousarray(rgb, dtype=np.float32), cv2.COLOR_RGB2GRAY)
    r = max(2, int(0.0025 * side))
    dark = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, ell(r))
    light = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, ell(r))
    thr = 0.09 - 0.06 * k
    strands = ((np.maximum(dark, light) > thr) & zone).astype(np.uint8)
    # chỉ giữ cấu trúc mảnh, dài (sợi), bỏ đốm/khối
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(strands, connectivity=8)
    keep = np.zeros(n, bool)
    for i in range(1, n):
        bw, bh, area = stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT], stats[i, cv2.CC_STAT_AREA]
        length = max(bw, bh)
        keep[i] = length >= 0.01 * side and area <= length * (2.5 * r + 1)
    m = keep[lbl].astype(np.uint8)
    return cv2.dilate(m, ell(1)).astype(np.float32)


class HairOp(Operation):
    key = "hair"
    label = "Tóc con / tóc bay"
    PARAMS = (Param("flyaway", "Xoá tóc con bay ra nền", 0.0, 0.0, 100.0, section="Tóc",
                    tip="Chỉ xoá sợi mảnh trên nền; không xử lý sợi tóc vắt ngang mặt"),)

    def is_identity(self, p):
        return p["flyaway"] == 0

    def analyze(self, rgb, p, ctx):
        if not B.seg_available():
            raise OpError("Thiếu mô hình Selfie Multiclass – không tìm được vùng tóc.")
        seg = B.segment_cached(rgb, ctx)
        if seg is None or seg["hair"].max() < 0.5:
            raise OpError("Không tìm thấy vùng tóc.")
        return {k: seg[k] for k in ("hair", "background")}

    def apply(self, rgb, p, seg):
        m = flyaway_mask(rgb, seg, p["flyaway"] / 100.0)
        return inpaint(rgb, m, "opencv", feather=1.0) if m.any() else np.array(rgb, dtype=np.float32)

    def describe(self, p, state):
        return [f"{self.label}: {p['flyaway']:.0f}"] if p["flyaway"] else []


__all__ = ["CleanupOp", "HairOp", "strokes_mask", "lama_available"]
