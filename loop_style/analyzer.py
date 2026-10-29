"""StyleAnalyzer: trích xuất đặc trưng phong cách từ pixel thật của ảnh.

Tất cả là đo lường xử lý ảnh truyền thống (thống kê màu, histogram, Laplacian, ước lượng nhiễu
Immerkær…). Thành phần AI duy nhất là bộ phát hiện khuôn mặt YuNet (nếu có) để định vị vùng da.
Ảnh được chuẩn hoá về cạnh dài ANALYSIS_SIDE trước khi đo để các chỉ số so sánh được giữa các ảnh.
Kết quả chỉ gồm kiểu Python thuần (float/list/dict) để lưu JSON.
"""
from __future__ import annotations

import logging
import time

import cv2
import numpy as np

from .config import ANALYSIS_SIDE, ANALYZER_VERSION
from .image_io import LoadedImage, load_image, resize_max
from .regions import RegionMasks, compute_masks, rgb_to_lab, zone_weights
from .regions import smoothstep as _smooth

log = logging.getLogger(__name__)

L_PCTS = [1, 5, 10, 25, 50, 75, 90, 95, 99]
MIN_REGION = 0.005   # vùng chiếm < 0.5% ảnh thì coi như không có (không đo)


def _r(x, n=3):
    return None if x is None else round(float(x), n)


def _wmean(v: np.ndarray, w: np.ndarray) -> float | None:
    s = float(w.sum())
    return float((v * w).sum() / s) if s > 1e-6 else None


def _region_stats(lab: np.ndarray, m: np.ndarray, total: int) -> dict | None:
    frac = float(m.sum()) / total
    if frac < MIN_REGION:
        return {"fraction": _r(frac, 4)}
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    mL, ma, mb = _wmean(L, m), _wmean(a, m), _wmean(b, m)
    ch = np.hypot(a, b)
    hue = (np.degrees(np.arctan2(mb, ma)) + 360) % 360
    sdL = float(np.sqrt(max(0.0, _wmean((L - mL) ** 2, m))))
    return {"fraction": _r(frac, 4), "L": _r(mL), "a": _r(ma), "b": _r(mb), "chroma": _r(_wmean(ch, m)),
            "hue": _r(hue, 2), "L_std": _r(sdL)}


def _noise_sigma(gray: np.ndarray) -> float:
    """Ước lượng độ lệch chuẩn nhiễu (thang 0–255) theo Immerkær (1996), bỏ qua vùng cạnh mạnh."""
    k = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    conv = cv2.filter2D(gray, cv2.CV_32F, k)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)
    flat = grad < np.percentile(grad, 60)
    if flat.sum() < 100:
        flat = np.ones_like(grad, bool)
    h, w = gray.shape
    return float(np.sqrt(np.pi / 2) * np.abs(conv[flat]).mean() / 6.0) if h > 2 and w > 2 else 0.0


def _dominant_colors(lab: np.ndarray, k: int = 5) -> list[dict]:
    px = lab.reshape(-1, 3)
    step = max(1, len(px) // 20000)
    data = np.ascontiguousarray(px[::step], dtype=np.float32)
    if len(data) < k:
        return []
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 0.5)
    cv2.setRNGSeed(7)  # kết quả ổn định giữa các lần chạy
    _, labels, centers = cv2.kmeans(data, k, None, crit, 2, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k) / len(labels)
    rgb = cv2.cvtColor(centers.reshape(1, -1, 3), cv2.COLOR_Lab2RGB).reshape(-1, 3)
    out = []
    for i in np.argsort(-counts):
        c = np.clip(rgb[i], 0, 1)
        out.append({"lab": [_r(v, 2) for v in centers[i]], "hex": "#%02x%02x%02x" % tuple(int(v * 255 + .5) for v in c),
                    "share": _r(counts[i], 4)})
    return out


def condition_vector(f: dict) -> list[float]:
    """Vector điều kiện chụp (0..~1 mỗi chiều) dùng để so khớp ảnh mới với ảnh mẫu cùng hoàn cảnh."""
    c = f["conditions"]
    return [c["key"] / 100.0, c["dynamic_range"] / 100.0, min(1.0, c["green_fraction"] * 3),
            min(1.0, c["sky_fraction"] * 5), float(np.clip(c["warmth"] / 40.0, -1, 1)),
            float(np.clip(c["saturation"] / 40.0, 0, 1.5))]


def _scene_labels(c: dict, shooting: dict) -> list[str]:
    tags = []
    if c["green_fraction"] > 0.12 or c["sky_fraction"] > 0.04:
        tags.append("ngoài trời")
    if c["key"] < 35:
        tags.append("tông tối (low-key)")
    elif c["key"] > 68:
        tags.append("tông sáng (high-key)")
    if c["warmth"] > 14 and c["neutral_b"] is not None and c["neutral_b"] > 5:
        tags.append("ánh sáng ấm / tungsten")
    elif c["warmth"] < -2:
        tags.append("ánh sáng lạnh")
    if shooting.get("flash") is not None and int(shooting["flash"]) & 1:
        tags.append("có flash")
    if shooting.get("iso") and shooting["iso"] >= 3200:
        tags.append("ISO cao")
    return tags or ["trung tính"]


class StyleAnalyzer:
    """Phân tích một ảnh -> dict đặc trưng (màu, ánh sáng, da, vùng, độ nét, điều kiện chụp)."""

    version = ANALYZER_VERSION

    def __init__(self, side: int = ANALYSIS_SIDE, detect_faces: bool = True):
        self.side = side
        self.detect_faces = detect_faces

    def analyze_path(self, path: str) -> dict:
        li = load_image(path, max_side=max(self.side, 1600))
        return self.analyze_loaded(li)

    def analyze_loaded(self, li: LoadedImage) -> dict:
        feats, _ = self.analyze_array(li.rgb, li.shooting)
        feats["meta"].update({"source_bit_depth": li.bit_depth, "icc_converted": li.icc_converted,
                              "orientation": li.orientation})
        return feats

    def analyze_array(self, rgb_in: np.ndarray, shooting: dict | None = None,
                      masks: RegionMasks | None = None) -> tuple[dict, RegionMasks]:
        t0 = time.time()
        shooting = shooting or {}
        face_rgb = resize_max(rgb_in, 1600)
        rgb = resize_max(rgb_in, self.side)
        h, w = rgb.shape[:2]
        total = h * w
        lab = rgb_to_lab(rgb)
        if masks is None:
            # tìm mặt trên ảnh lớn hơn rồi thu mặt nạ về kích thước phân tích
            fl = rgb_to_lab(face_rgb)
            masks = compute_masks(face_rgb, fl, detect=self.detect_faces)
        if masks.skin.shape[:2] != (h, w):
            masks = masks.resized(w, h)
        L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
        chroma = np.hypot(a, b)
        u8 = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
        hsv = cv2.cvtColor(u8, cv2.COLOR_RGB2HSV).astype(np.float32)
        sat, val = hsv[..., 1] / 255.0, hsv[..., 2] / 255.0

        # --- Màu sắc
        rg = rgb[..., 0] - rgb[..., 1]
        yb = 0.5 * (rgb[..., 0] + rgb[..., 1]) - rgb[..., 2]
        colorfulness = np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean())
        hue = (np.degrees(np.arctan2(b, a)) + 360) % 360
        hue_hist, _ = np.histogram(hue, bins=18, range=(0, 360), weights=chroma)
        hue_hist = hue_hist / max(hue_hist.sum(), 1e-6)
        sh, mid, hi = zone_weights(L)
        # Color grading = sắc độ phủ lên các tông GẦN TRUNG TÍNH của từng vùng sáng. Loại da / lá / trời và
        # điểm màu rất đậm để màu của vật thể (váy đỏ, cây xanh) không bị hiểu nhầm thành grading.
        tone_w = (1 - np.clip(masks.skin + masks.green + masks.sky, 0, 1)) * (1 - _smooth(14.0, 32.0, chroma))
        grading = {}
        for name, z in (("shadows", sh), ("midtones", mid), ("highlights", hi)):
            zw = z * tone_w
            grading[name] = {"a": _r(_wmean(a, zw)), "b": _r(_wmean(b, zw)), "chroma": _r(_wmean(chroma, z)),
                             "weight": _r(z.mean(), 4), "support": _r(zw.mean(), 4)}
        nmask = masks.neutral
        neutral_a, neutral_b = _wmean(a, nmask), _wmean(b, nmask)
        color = {
            "rgb_mean": [_r(v, 4) for v in rgb.reshape(-1, 3).mean(0)],
            "rgb_std": [_r(v, 4) for v in rgb.reshape(-1, 3).std(0)],
            "lab_mean": [_r(L.mean()), _r(a.mean()), _r(b.mean())],
            "hsv_sat_mean": _r(sat.mean(), 4), "hsv_sat_p90": _r(np.percentile(sat, 90), 4),
            "hsv_val_mean": _r(val.mean(), 4),
            "chroma_mean": _r(chroma.mean()), "chroma_p50": _r(np.median(chroma)), "chroma_p90": _r(np.percentile(chroma, 90)),
            "colorfulness": _r(colorfulness * 100, 2),
            "hue_hist": [_r(v, 4) for v in hue_hist],
            "grading": grading,
            "neutral": {"a": _r(neutral_a), "b": _r(neutral_b), "fraction": _r(nmask.mean(), 4)},
            "dominant": _dominant_colors(lab),
        }

        # --- Ánh sáng
        pcts = np.percentile(L, L_PCTS)
        hist_L, _ = np.histogram(L, bins=32, range=(0, 100))
        hist_L = hist_L / total
        blur_big = cv2.GaussianBlur(L, (0, 0), max(2.0, self.side / 64))
        light = {
            "L_pct": [_r(v, 2) for v in pcts],
            "L_mean": _r(L.mean()), "L_std": _r(L.std()),
            "dynamic_range": _r(pcts[-1] - pcts[0]),
            "clip_high": _r((rgb.max(axis=2) >= 0.996).mean(), 5),
            "clip_low": _r((rgb.max(axis=2) <= 0.004).mean(), 5),
            "shadow_L": _r(_wmean(L, sh)), "highlight_L": _r(_wmean(L, hi)),
            "local_contrast": _r(np.abs(L - blur_big).mean()),
            "hist_L": [_r(v, 5) for v in hist_L],
        }

        # --- Da
        skin_stats = _region_stats(lab, masks.skin, total) or {}
        skin = {"face_count": len(masks.faces), "face_method": masks.face_method,
                "from_faces": masks.skin_from_faces, **skin_stats}
        skin["detected"] = skin.get("L") is not None
        if skin["detected"]:
            m = masks.skin > 0.5
            if m.sum() > 50:
                fine = L - cv2.GaussianBlur(L, (0, 0), 1.5)
                skin["texture"] = _r(np.abs(fine[m]).mean())  # độ chi tiết/mịn bề mặt da
            # Đánh giá khuyết điểm da cần mô hình chuyên dụng -> không ước lượng
            skin["blemish"] = None
        skin["reliable"] = bool(skin["detected"] and masks.skin_from_faces)

        # --- Vùng đặc biệt
        regions = {"green": _region_stats(lab, masks.green, total), "sky": _region_stats(lab, masks.sky, total),
                   "white": _region_stats(lab, masks.white, total)}
        wm = masks.white > 0.5
        if wm.sum() > 50:
            regions["white"]["clip"] = _r((rgb[wm].max(axis=1) >= 0.996).mean(), 5)

        # --- Độ nét & nhiễu
        gray = cv2.cvtColor(u8, cv2.COLOR_RGB2GRAY).astype(np.float32)
        lap = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
        loc_mean = cv2.blur(L, (5, 5))
        loc_sd = np.sqrt(np.maximum(cv2.blur(L * L, (5, 5)) - loc_mean ** 2, 0))
        detail = {"sharpness": _r(lap.var(), 2), "noise_sigma": _r(_noise_sigma(gray), 3),
                  "micro_contrast": _r(loc_sd.mean())}

        # --- Điều kiện chụp
        cond = {"key": float(pcts[4]), "dynamic_range": float(pcts[-1] - pcts[0]),
                "green_fraction": float(masks.green.mean()), "sky_fraction": float(masks.sky.mean()),
                "warmth": float(b.mean() - 0.3 * a.mean()), "neutral_b": neutral_b,
                "saturation": float(chroma.mean())}
        cond = {k: (_r(v, 4) if v is not None else None) for k, v in cond.items()}
        cond["labels"] = _scene_labels(cond, shooting)

        feats = {"analyzer_version": ANALYZER_VERSION, "color": color, "light": light, "skin": skin,
                 "regions": regions, "detail": detail, "conditions": cond,
                 "shooting": {k: v for k, v in shooting.items()},
                 "meta": {"analysis_size": [w, h], "seconds": _r(time.time() - t0, 3)}}
        feats["conditions"]["vector"] = [_r(v, 4) for v in condition_vector(feats)]
        return feats, masks
