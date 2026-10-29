"""StyleTransferEngine: áp dụng hồ sơ phong cách đã học vào ảnh mới.

Quy trình: đọc ảnh -> phân tích ảnh mới (cùng StyleAnalyzer) -> chọn trọng số ảnh mẫu theo điều kiện chụp ->
lập KẾ HOẠCH CHỈNH (AdjustmentPlan: các thông số số học cụ thể, có giới hạn an toàn) -> render trên ảnh độ
phân giải gốc -> trộn theo cường độ 0–100%.

Toàn bộ phép biến đổi là xử lý ảnh truyền thống trong không gian Lab: đường cong tông (nội suy đơn điệu),
dịch a*/b* (cân bằng trắng, split-toning theo vùng sáng), co giãn chroma kiểu vibrance, xoay hue có mặt nạ,
unsharp mask tần số thấp (clarity). Không có phép biến đổi hình học nào -> không đổi khuôn mặt/cơ thể/bố cục.

Kiến trúc backend: StyleBackend định nghĩa plan()/render(); TraditionalBackend là bản hiện tại. Có thể thêm
backend học sâu (ví dụ dự đoán 3D LUT) sau này mà không phải viết lại UI/lưu trữ.
"""
from __future__ import annotations

import logging
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .analyzer import StyleAnalyzer
from .config import ANALYSIS_SIDE, ENGINE_VERSION
from .image_io import LoadedImage, load_image, resize_max, save_image
from .profile import GROUPS, StyleProfile, aggregate, agg_get, condition_weights, merge_settings
from .regions import RegionMasks, lab_to_rgb, rgb_to_lab, smoothstep, zone_weights

log = logging.getLogger(__name__)


class EngineError(Exception):
    pass


# Giới hạn an toàn (đơn vị Lab). Engine không bao giờ dịch quá các mức này dù hồ sơ yêu cầu.
LIMITS = {
    "tone_mid": 14.0, "tone_end": 7.0, "wb_a": 5.0, "wb_b": 8.0, "grade": 6.0, "sat": (0.8, 1.3),
    "skin_ab": 5.0, "skin_L_down": 4.0, "green_hue": 12.0, "green_chroma": (0.75, 1.25), "region_L": 6.0,
    "sky_hue": 10.0, "sky_chroma": (0.8, 1.25), "white_ab": 3.0, "white_max_chroma": 5.0, "detail": (-0.3, 0.6),
}
DAMP = 0.85    # chỉ đi 85% quãng đường tới mục tiêu: giữ một phần đặc tính riêng của ảnh mới


def _c(x, lo, hi):
    return float(min(hi, max(lo, x)))


@dataclass
class PreparedInput:
    """Ảnh mới đã phân tích: bản thu nhỏ, đặc trưng, mặt nạ vùng (tính một lần, dùng cho preview & xuất)."""
    small: np.ndarray
    features: dict
    masks: RegionMasks


@dataclass
class AdjustmentPlan:
    engine_version: int = ENGINE_VERSION
    backend: str = "traditional-v1"
    profile_id: str = ""
    profile_name: str = ""
    matching: dict = field(default_factory=dict)
    tone: dict | None = None             # {"x": [...], "y": [...]} điểm neo đường cong L*
    white_balance: dict | None = None    # {"da", "db"}
    grading: dict | None = None          # {"shadows": [da, db], ...}
    saturation: dict | None = None       # {"factor"}
    skin: dict | None = None             # {"dL", "da", "db"}
    greens: dict | None = None           # {"dhue", "chroma", "dL"}
    sky: dict | None = None
    whites: dict | None = None           # {"da", "db", "max_chroma"}
    detail: dict | None = None           # {"amount", "sigma_frac"}
    skin_protect: float = 0.7
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _pchip(x: np.ndarray, y: np.ndarray, xi: np.ndarray) -> np.ndarray:
    """Nội suy Hermite đơn điệu (Fritsch–Carlson): đường cong tông không bao giờ đảo chiều."""
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros_like(y)
    m[1:-1] = np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / (d[:-1] + d[1:] + 1e-12), 0.0)
    m[0], m[-1] = d[0], d[-1]
    idx = np.clip(np.searchsorted(x, xi) - 1, 0, len(x) - 2)
    t = (xi - x[idx]) / h[idx]
    h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
    h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    return h00 * y[idx] + h10 * h[idx] * m[idx] + h01 * y[idx + 1] + h11 * h[idx] * m[idx + 1]


def tone_lut(plan_tone: dict, n: int = 1025) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(plan_tone["x"], dtype=np.float64)
    y = np.asarray(plan_tone["y"], dtype=np.float64)
    xi = np.linspace(0, 100, n)
    yi = np.maximum.accumulate(np.clip(_pchip(x, y, xi), 0, 100))
    # Trần làm sáng (đơn điệu tăng nên min() vẫn giữ đường cong đơn điệu): dưới L*60 nâng tối đa +20,
    # từ L*60 trở lên chỉ dùng tối đa 50% khoảng trống còn lại -> không làm cháy váy cưới
    cap = np.where(xi < 60, xi + 20.0, 50.0 + 0.5 * xi)
    # Sàn: vùng tối không bị dìm quá 40% -> giữ chi tiết tóc, vest đen
    yi = np.maximum(np.minimum(yi, cap), xi * 0.6)
    return xi.astype(np.float32), yi.astype(np.float32)


def _rotate_ab(a, b, theta_deg_map):
    t = np.radians(theta_deg_map)
    ct, st = np.cos(t), np.sin(t)
    return a * ct - b * st, a * st + b * ct


def _wmean(v, w):
    s = float(w.sum())
    return float((v * w).sum() / s) if s > 1e-6 else None


class TraditionalBackend:
    name = "traditional-v1"

    # ---------------------------------------------------------------- lập kế hoạch
    def plan(self, prep: PreparedInput, profile: StyleProfile, settings: dict) -> AdjustmentPlan:
        usable = profile.usable_samples()
        if not usable:
            raise EngineError(f"Hồ sơ '{profile.name}' chưa có ảnh mẫu đã phân tích. Hãy thêm ảnh và bấm Phân tích.")
        f_in = prep.features
        plan = AdjustmentPlan(profile_id=profile.id, profile_name=profile.name,
                              skin_protect=settings.get("skin_protect", 70) / 100.0)
        # 1) chọn ảnh mẫu cùng điều kiện chụp
        weights = np.ones(len(usable))
        mode = "all"
        if settings.get("condition_matching", True) and len(usable) >= 3:
            w = condition_weights(usable, f_in["conditions"]["vector"])
            n_eff = float(w.sum() ** 2 / max((w ** 2).sum(), 1e-9))
            if w.sum() >= 0.6 and n_eff >= 1.5:
                weights = 0.15 + 0.85 * w   # vẫn giữ một phần phong cách chung của cả hồ sơ
                mode = "condition"
            else:
                plan.notes.append("Không có ảnh mẫu nào cùng điều kiện ánh sáng với ảnh này – dùng toàn bộ hồ sơ "
                                  "và giảm mức điều chỉnh.")
        top = np.argsort(-weights)[:3]
        plan.matching = {"mode": mode, "n_samples": len(usable),
                         "effective_samples": round(float(weights.sum() ** 2 / (weights ** 2).sum()), 2),
                         "top": [{"file": Path(usable[i].path).name, "weight": round(float(weights[i]), 3)} for i in top],
                         "input_labels": f_in["conditions"].get("labels", [])}
        agg = aggregate([s.features for s in usable], list(weights))
        conf = (profile.confidence or {}).get("score", 0.5)
        # độ tin cậy thấp + không khớp điều kiện -> điều chỉnh nhẹ hơn
        damp = DAMP * (0.75 if mode == "all" and len(usable) >= 3 else 1.0) * (0.6 + 0.4 * min(1.0, conf / 0.5))
        off = settings.get("offsets", {})
        g = lambda k, i=None: agg_get(agg, k, i)  # noqa: E731

        # 2) đường cong tông L* theo percentile
        in_p = np.asarray(f_in["light"]["L_pct"], dtype=np.float64)
        tg_p = g("light.L_pct")
        if tg_p is not None:
            tg_p = np.asarray(tg_p)
            lim = np.array([LIMITS["tone_end"], 10, 12, LIMITS["tone_mid"], LIMITS["tone_mid"], LIMITS["tone_mid"],
                            12, 10, LIMITS["tone_end"]])
            delta = np.clip((tg_p - in_p) * damp, -lim, lim) + float(off.get("exposure", 0)) * 8.0
            dst = in_p + delta
            dst[0] = max(dst[0], in_p[0] - 4.0, 0.3)            # không dìm điểm đen
            dst[-1] = min(dst[-1], max(in_p[-1], 97.5))          # không đẩy điểm trắng tới cháy
            xs, ys = [0.0], [0.0]
            for xv, yv in zip(in_p, dst):
                if xv - xs[-1] >= 0.8 and 0.5 < xv < 99.5:
                    xs.append(float(xv))
                    ys.append(float(max(yv, ys[-1] + 0.2)))
            xs.append(100.0)
            ys.append(max(100.0, ys[-1] + 0.1))
            plan.tone = {"x": [round(v, 3) for v in xs], "y": [round(min(v, 100.0), 3) for v in ys]}

        # 3) cân bằng trắng: so màu các điểm gần trung tính
        na, nb = f_in["color"]["neutral"]["a"], f_in["color"]["neutral"]["b"]
        ta, tb = g("color.neutral.a"), g("color.neutral.b")
        da = db = 0.0
        if None not in (na, nb, ta, tb):
            da = _c((ta - na) * damp, -LIMITS["wb_a"], LIMITS["wb_a"])
            db = _c((tb - nb) * damp, -LIMITS["wb_b"], LIMITS["wb_b"])
        da += float(off.get("tint", 0)) * 4.0
        db += float(off.get("warmth", 0)) * 6.0
        plan.white_balance = {"da": round(da, 3), "db": round(db, 3)}

        # 4) split-toning theo vùng tối / trung / sáng (sau khi đã cân bằng trắng)
        grading = {}
        for z in ("shadows", "midtones", "highlights"):
            ia, ib = f_in["color"]["grading"][z]["a"], f_in["color"]["grading"][z]["b"]
            za, zb = g(f"color.grading.{z}.a"), g(f"color.grading.{z}.b")
            if None in (ia, ib, za, zb):
                grading[z] = [0.0, 0.0]
                continue
            grading[z] = [round(_c((za - (ia + da)) * damp, -LIMITS["grade"], LIMITS["grade"]), 3),
                          round(_c((zb - (ib + db)) * damp, -LIMITS["grade"], LIMITS["grade"]), 3)]
        plan.grading = grading

        # 5) độ bão hoà (vibrance)
        tc, ic = g("color.chroma_mean"), f_in["color"]["chroma_mean"]
        fac = 1.0
        if tc and ic and ic > 1.0:
            fac = 1.0 + (tc / ic - 1.0) * damp
        fac = _c(fac * (1.0 + float(off.get("saturation", 0)) * 0.3), *LIMITS["sat"])
        plan.saturation = {"factor": round(fac, 4)}

        # 6) clarity / tương phản vi mô
        tl, il = g("light.local_contrast"), f_in["light"]["local_contrast"]
        if tl and il and il > 0.3:
            plan.detail = {"amount": round(_c((tl / il - 1.0) * damp, *LIMITS["detail"]), 4), "sigma_frac": 1 / 64}

        # 7) các vùng cục bộ: đo lại trên ảnh đã chỉnh toàn cục rồi mới tính độ lệch còn lại
        mid = self.render(prep.small, plan, prep.masks, groups={k: k in ("tone", "white_balance", "grading",
                                                                          "saturation") for k in GROUPS})
        lab = rgb_to_lab(mid)
        L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
        m = prep.masks
        max_lift = float(settings.get("max_skin_lift", 4.0))
        skin_in = f_in["skin"]
        if skin_in.get("detected") and g("skin.L") is not None and m.skin.mean() > 0.002:
            cur = (_wmean(L, m.skin), _wmean(a, m.skin), _wmean(b, m.skin))
            if None not in cur:
                reliable = skin_in.get("reliable") and (profile.confidence or {}).get("skin_samples", 0) > 0
                k = damp * (1.0 if reliable else 0.4)
                sL = _c((g("skin.L") - cur[0]) * k, -LIMITS["skin_L_down"], max_lift)
                sa = _c((g("skin.a") - cur[1]) * k, -LIMITS["skin_ab"], LIMITS["skin_ab"])
                sb = _c((g("skin.b") - cur[2]) * k, -LIMITS["skin_ab"], LIMITS["skin_ab"])
                # giữ hue da trong dải tự nhiên (~25°–70° trên mặt phẳng a*b*) và không làm da bệt màu
                na_, nb_ = cur[1] + sa, cur[2] + sb
                hue = math.degrees(math.atan2(nb_, na_))
                ch = math.hypot(na_, nb_)
                if not (25.0 <= hue <= 70.0) or ch < 0.6 * math.hypot(cur[1], cur[2]):
                    sa, sb = sa * 0.3, sb * 0.3
                    plan.notes.append("Đã giảm chỉnh màu da để giữ tông da tự nhiên.")
                plan.skin = {"dL": round(sL, 3), "da": round(sa, 3), "db": round(sb, 3), "reliable": bool(reliable)}
                if not reliable:
                    plan.notes.append("Vùng da chỉ ước lượng theo màu (không chắc chắn có khuôn mặt) -> chỉnh da rất nhẹ.")

        def region_plan(mask, key, hue_lim, chroma_lim):
            if mask.mean() < 0.005 or g(f"regions.{key}.hue") is None:
                return None
            cur_a, cur_b, cur_L = _wmean(a, mask), _wmean(b, mask), _wmean(L, mask)
            if None in (cur_a, cur_b, cur_L):
                return None
            cur_h = math.degrees(math.atan2(cur_b, cur_a)) % 360
            cur_c = math.hypot(cur_a, cur_b)
            dh = (g(f"regions.{key}.hue") - cur_h + 180) % 360 - 180
            cf = g(f"regions.{key}.chroma") / cur_c if cur_c > 2 else 1.0
            return {"dhue": round(_c(dh * damp, -hue_lim, hue_lim), 3),
                    "chroma": round(_c(1 + (cf - 1) * damp, *chroma_lim), 4),
                    "dL": round(_c((g(f"regions.{key}.L") - cur_L) * damp * 0.5, -LIMITS["region_L"], LIMITS["region_L"]), 3)}

        plan.greens = region_plan(m.green, "green", LIMITS["green_hue"], LIMITS["green_chroma"])
        plan.sky = region_plan(m.sky, "sky", LIMITS["sky_hue"], LIMITS["sky_chroma"])

        if m.white.mean() > 0.002:
            wa, wb = _wmean(a, m.white), _wmean(b, m.white)
            ta_, tb_ = g("regions.white.a"), g("regions.white.b")
            if None not in (wa, wb):
                if None in (ta_, tb_):
                    ta_, tb_ = wa, wb
                # vùng trắng luôn gần trung tính: mục tiêu bị kẹp trong ±4 a*b*
                ta_, tb_ = _c(ta_, -4, 4), _c(tb_, -4, 6)
                plan.whites = {"da": round(_c((ta_ - wa) * damp, -LIMITS["white_ab"], LIMITS["white_ab"]), 3),
                               "db": round(_c((tb_ - wb) * damp, -LIMITS["white_ab"], LIMITS["white_ab"]), 3),
                               "max_chroma": LIMITS["white_max_chroma"]}
        if f_in["light"]["clip_high"] > 0.02:
            plan.notes.append(f"Ảnh gốc đã cháy sáng {f_in['light']['clip_high'] * 100:.1f}% – phần cháy không khôi phục được.")
        return plan

    # ---------------------------------------------------------------- render
    STRIP_PIXELS = 6_000_000   # ảnh lớn hơn được render theo dải ngang để giới hạn RAM

    def render(self, rgb: np.ndarray, plan: AdjustmentPlan, masks: RegionMasks,
               groups: dict | None = None) -> np.ndarray:
        groups = {k: True for k in GROUPS} if groups is None else groups
        h, w = rgb.shape[:2]
        if masks.skin.shape[:2] != (h, w):
            masks = masks.resized(w, h)
        sigma = max(1.5, max(h, w) * plan.detail["sigma_frac"]) if plan.detail else 1.5
        if h * w <= self.STRIP_PIXELS:
            return self._render_core(rgb, plan, masks, groups, sigma)
        # Mọi bước là phép theo từng pixel, trừ Gaussian của clarity -> mỗi dải có lề chồng 3σ nên kết quả liền mạch
        rows = max(64, self.STRIP_PIXELS // w)
        margin = int(math.ceil(3 * sigma)) + 2
        out = np.empty_like(rgb, dtype=np.float32)
        for y0 in range(0, h, rows):
            y1 = min(h, y0 + rows)
            a0, a1 = max(0, y0 - margin), min(h, y1 + margin)
            sub = RegionMasks(*(m[a0:a1] for m in (masks.skin, masks.green, masks.sky, masks.white, masks.neutral)),
                              [], masks.face_method, masks.skin_from_faces)
            res = self._render_core(rgb[a0:a1], plan, sub, groups, sigma)
            out[y0:y1] = res[y0 - a0: y0 - a0 + (y1 - y0)]
        return out

    def _render_core(self, rgb: np.ndarray, plan: AdjustmentPlan, masks: RegionMasks, groups: dict,
                     sigma: float) -> np.ndarray:
        on = lambda k: groups.get(k, True)  # noqa: E731
        lab = rgb_to_lab(rgb)
        L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
        protect = 1.0 - masks.skin * plan.skin_protect

        if on("tone") and plan.tone:
            xi, yi = tone_lut(plan.tone)
            L = np.interp(L, xi, yi).astype(np.float32)
        if on("white_balance") and plan.white_balance:
            # cân bằng trắng tác động đều, nhưng da chỉ nhận 60% để không đổi màu da đột ngột
            k = 1.0 - 0.4 * masks.skin * plan.skin_protect
            a = a + plan.white_balance["da"] * k
            b = b + plan.white_balance["db"] * k
        if on("grading") and plan.grading:
            sh, mid, hi = zone_weights(L)
            ga = sh * plan.grading["shadows"][0] + mid * plan.grading["midtones"][0] + hi * plan.grading["highlights"][0]
            gb = sh * plan.grading["shadows"][1] + mid * plan.grading["midtones"][1] + hi * plan.grading["highlights"][1]
            # vùng trắng (váy cưới) chỉ nhận một phần grading để không bị ám màu
            wprot = protect * (1.0 - 0.6 * masks.white)
            a = a + ga * wprot
            b = b + gb * wprot
        if on("saturation") and plan.saturation and abs(plan.saturation["factor"] - 1) > 1e-4:
            f = plan.saturation["factor"]
            ch = np.hypot(a, b)
            if f > 1:  # vibrance: màu đã đậm tăng ít hơn
                pf = 1 + (f - 1) * (1 - smoothstep(35.0, 75.0, ch))
            else:
                pf = np.full_like(ch, f)
            pf = 1 + (pf - 1) * protect
            a, b = a * pf, b * pf
        for key, mask in (("greens", masks.green), ("sky", masks.sky)):
            rp = getattr(plan, key)
            if on(key) and rp:
                a, b = _rotate_ab(a, b, rp["dhue"] * mask)
                cf = 1 + (rp["chroma"] - 1) * mask
                a, b = a * cf, b * cf
                L = L + rp["dL"] * mask
        if on("skin") and plan.skin:
            a = a + plan.skin["da"] * masks.skin
            b = b + plan.skin["db"] * masks.skin
            L = L + plan.skin["dL"] * masks.skin
        if on("whites") and plan.whites:
            wm = masks.white
            a = a + plan.whites["da"] * wm
            b = b + plan.whites["db"] * wm
            ch = np.hypot(a, b)
            mc = plan.whites["max_chroma"]
            scale = np.where(ch > mc, mc / np.maximum(ch, 1e-6), 1.0)
            s = 1 + (scale - 1) * wm * smoothstep(80.0, 92.0, L)
            a, b = a * s, b * s
        if on("detail") and plan.detail and abs(plan.detail["amount"]) > 1e-3:
            base = cv2.GaussianBlur(L, (0, 0), sigma)
            _, mid, _ = zone_weights(L)
            amt = plan.detail["amount"] * (0.35 + 0.65 * mid) * protect
            L = L + amt * (L - base)
        L = np.clip(L, 0, 100)
        out = lab_to_rgb(np.dstack([L, a, b]).astype(np.float32))
        out = np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=0.0)
        return preserve_gamut(rgb, out)


def preserve_gamut(src: np.ndarray, out: np.ndarray, hi: float = 0.992, lo: float = 0.006) -> np.ndarray:
    """Pixel chưa cháy / chưa bệt đen trong ảnh gốc thì không được cháy / bệt sau khi chỉnh: co phần thay đổi
    của pixel đó lại (theo kênh vượt ngưỡng nhiều nhất) thay vì cắt cứng -> giữ chi tiết váy cưới, vest đen."""
    d = out - src
    k = np.ones(src.shape[:2], np.float32)
    top = np.maximum(src, hi)        # kênh đã sát trắng thì không được sáng thêm
    over = out > top
    if over.any():
        kk = np.where(over, (top - src) / np.maximum(d, 1e-6), 1.0).min(axis=2)
        k = np.minimum(k, kk)
    bottom = np.minimum(src, lo)     # kênh đã sát đen thì không được tối thêm
    under = out < bottom
    if under.any():
        kk = np.where(under, (src - bottom) / np.maximum(-d, 1e-6), 1.0).min(axis=2)
        k = np.minimum(k, kk)
    k = np.clip(k, 0.0, 1.0)[..., None]
    return np.clip(src + d * k, 0.0, 1.0).astype(np.float32)


class StyleTransferEngine:
    def __init__(self, backend: TraditionalBackend | None = None, analyzer: StyleAnalyzer | None = None):
        self.backend = backend or TraditionalBackend()
        self.analyzer = analyzer or StyleAnalyzer()

    def prepare(self, li: LoadedImage | np.ndarray, shooting: dict | None = None) -> PreparedInput:
        rgb = li.rgb if isinstance(li, LoadedImage) else li
        shooting = li.shooting if isinstance(li, LoadedImage) else shooting
        small = resize_max(rgb, 1600)
        feats, masks = self.analyzer.analyze_array(small, shooting)
        small_a = resize_max(small, ANALYSIS_SIDE)
        return PreparedInput(small=small_a, features=feats, masks=masks.resized(small_a.shape[1], small_a.shape[0]))

    def plan(self, prep: PreparedInput, profile: StyleProfile, settings: dict | None = None) -> AdjustmentPlan:
        return self.backend.plan(prep, profile, merge_settings(settings if settings is not None else profile.settings))

    def render(self, rgb: np.ndarray, plan: AdjustmentPlan, prep: PreparedInput, strength: float = 1.0,
               groups: dict | None = None) -> np.ndarray:
        """strength 0..1. strength=0 trả về đúng ảnh đầu vào (không qua chuyển đổi màu)."""
        strength = _c(strength, 0.0, 1.0)
        if strength <= 0.0 or (groups is not None and not any(groups.values())):
            return rgb
        styled = self.backend.render(rgb, plan, prep.masks, groups)
        if strength >= 1.0:
            return styled
        out = rgb + (styled - rgb) * np.float32(strength)
        return np.clip(out, 0.0, 1.0).astype(np.float32)

    def apply(self, li: LoadedImage, profile: StyleProfile, strength: float | None = None,
              groups: dict | None = None, settings: dict | None = None):
        settings = merge_settings(settings if settings is not None else profile.settings)
        if strength is None:
            strength = settings["strength"] / 100.0
        if groups is None:
            groups = settings["groups"]
        prep = self.prepare(li)
        plan = self.plan(prep, profile, settings)
        return self.render(li.rgb, plan, prep, strength, groups), plan, prep

    def apply_file(self, in_path: str | Path, out_path: str | Path, profile: StyleProfile,
                   strength: float | None = None, groups: dict | None = None, quality: int = 95,
                   overwrite: bool = False) -> tuple[Path, AdjustmentPlan]:
        li = load_image(in_path)
        out, plan, _ = self.apply(li, profile, strength, groups)
        return save_image(out, out_path, source=li, quality=quality, overwrite=overwrite), plan


def unique_output_path(out_dir: str | Path, src: str | Path, suffix: str, ext: str = ".jpg") -> Path:
    """Tên file xuất không trùng file nào đã có (không bao giờ ghi đè)."""
    out_dir = Path(out_dir)
    stem = Path(src).stem + (f"_{suffix}" if suffix else "")
    stem = "".join(ch if ch.isalnum() or ch in "-_ ." else "_" for ch in stem)
    p = out_dir / f"{stem}{ext}"
    k = 2
    while p.exists() or (Path(src).resolve() == p.resolve()):
        p = out_dir / f"{stem}_{k}{ext}"
        k += 1
    return p
