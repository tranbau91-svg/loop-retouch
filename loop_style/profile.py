"""StyleProfile: hồ sơ phong cách và cách tổng hợp đặc trưng từ nhiều ảnh mẫu.

Phân biệt rõ 4 lớp dữ liệu:
- Reference image (Sample.path): ảnh mẫu người dùng cung cấp – chỉ lưu đường dẫn + dấu vân tay file.
- Extracted style features (Sample.features): số đo trích xuất từ pixel của từng ảnh mẫu.
- Editable parameters (StyleProfile.recommended + settings): mục tiêu tổng hợp và thiết lập người dùng xác nhận;
  engine dùng chúng để lập kế hoạch chỉnh cụ thể cho từng ảnh mới.
- Learned model (StyleProfile.learned_model): hiện LUÔN là None – hệ thống CHƯA huấn luyện mô hình học sâu nào.
Tổng hợp dùng median/percentile (robust) để giảm ảnh hưởng của ảnh ngoại lệ.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime

import numpy as np

from .config import ANALYZER_VERSION

GROUPS = {
    "tone": "Tông sáng & tương phản",
    "white_balance": "Cân bằng trắng",
    "grading": "Color grading (tối / trung / sáng)",
    "saturation": "Độ bão hoà",
    "skin": "Tông da",
    "greens": "Màu xanh lá",
    "sky": "Bầu trời",
    "whites": "Bảo vệ vùng trắng / váy cưới",
    "detail": "Độ trong (tương phản vi mô)",
}

DEFAULT_SETTINGS = {
    "strength": 80,                 # % mặc định khi áp dụng
    "groups": {k: True for k in GROUPS},
    "skin_protect": 70,             # % giảm color grading trên da
    "max_skin_lift": 4.0,           # L* tối đa được làm sáng da (tránh làm trắng da quá mức)
    "condition_matching": True,     # ưu tiên ảnh mẫu cùng điều kiện ánh sáng với ảnh mới
    "offsets": {"exposure": 0.0, "warmth": 0.0, "tint": 0.0, "saturation": 0.0},
    "confirmed": False,
    "confirmed_at": None,
}

# (khoá, chỉ số trong vector hoặc None, sàn MAD) – dùng phát hiện ảnh ngoại lệ và đo độ phân tán
CORE_METRICS = [
    ("light.L_mean", None, 3.0), ("light.L_std", None, 2.0), ("color.chroma_mean", None, 2.0),
    ("color.lab_mean", 1, 1.5), ("color.lab_mean", 2, 2.0), ("color.grading.highlights.b", None, 2.0),
    ("color.grading.shadows.b", None, 2.0),
]
_SKIP = {"dominant", "labels", "shooting", "meta", "analyzer_version", "face_method", "from_faces", "detected",
         "reliable", "blemish", "vector"}


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class Sample:
    path: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    fingerprint: str = ""
    added_at: str = field(default_factory=now_iso)
    excluded: bool = False
    status: str = "pending"          # pending | ok | error | missing
    error: str | None = None
    features: dict | None = None
    analyzed_at: str | None = None
    analyzer_version: int | None = None
    thumb: str | None = None
    width: int | None = None
    height: int | None = None

    @property
    def usable(self) -> bool:
        return (not self.excluded and self.features is not None
                and self.analyzer_version == ANALYZER_VERSION and self.status in ("ok", "missing"))


@dataclass
class StyleProfile:
    name: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    description: str = ""
    created_at: str = field(default_factory=now_iso)
    updated_at: str = field(default_factory=now_iso)
    analyzer_version: int = ANALYZER_VERSION
    status: str = "empty"            # empty | needs_analysis | ready | error
    error: str | None = None
    samples: list[Sample] = field(default_factory=list)
    aggregate: dict = field(default_factory=dict)
    recommended: dict = field(default_factory=dict)
    confidence: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    settings: dict = field(default_factory=lambda: _deep_copy(DEFAULT_SETTINGS))
    learned_model: dict | None = None  # chưa có mô hình học sâu được huấn luyện

    def usable_samples(self) -> list[Sample]:
        return [s for s in self.samples if s.usable]

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "StyleProfile":
        d = dict(d)
        samples = [Sample(**s) for s in d.pop("samples", [])]
        p = StyleProfile(**{k: v for k, v in d.items() if k in StyleProfile.__dataclass_fields__})
        p.samples = samples
        p.settings = merge_settings(p.settings)
        return p


def _deep_copy(d):
    import copy
    return copy.deepcopy(d)


def merge_settings(s: dict | None) -> dict:
    out = _deep_copy(DEFAULT_SETTINGS)
    for k, v in (s or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------- tổng hợp thống kê

def flatten(f: dict, prefix: str = "") -> dict[str, np.ndarray]:
    out = {}
    for k, v in f.items():
        if k in _SKIP:
            continue
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[key] = np.array(float(v))
        elif isinstance(v, list) and v and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            out[key] = np.array(v, dtype=np.float64)
    return out


def weighted_quantile(values: np.ndarray, q: float, weights: np.ndarray) -> np.ndarray:
    """Quantile có trọng số theo trục 0 (hỗ trợ giá trị vector)."""
    values = np.asarray(values, dtype=np.float64)
    order = np.argsort(values, axis=0)
    v = np.take_along_axis(values, order, axis=0)
    w = weights[order] if values.ndim == 1 else np.take_along_axis(
        np.broadcast_to(weights.reshape((-1,) + (1,) * (values.ndim - 1)), values.shape), order, axis=0)
    cw = np.cumsum(w, axis=0)
    cw = (cw - 0.5 * w) / cw[-1]
    if values.ndim == 1:
        return np.interp(q, cw, v)
    flat_v = v.reshape(len(v), -1)
    flat_c = cw.reshape(len(v), -1)
    res = np.array([np.interp(q, flat_c[:, j], flat_v[:, j]) for j in range(flat_v.shape[1])])
    return res.reshape(values.shape[1:])


def aggregate(features: list[dict], weights: list[float] | None = None) -> dict[str, dict]:
    """Median + p25/p75 (có trọng số) cho mọi chỉ số số học. Bỏ qua giá trị thiếu (None) từng ảnh."""
    if not features:
        return {}
    flats = [flatten(f) for f in features]
    w_all = np.ones(len(features)) if weights is None else np.asarray(weights, dtype=np.float64)
    keys = sorted(set().union(*[set(f) for f in flats]))
    out = {}
    for k in keys:
        idx = [i for i, f in enumerate(flats) if k in f and np.all(np.isfinite(f[k]))]
        if not idx:
            continue
        shapes = {flats[i][k].shape for i in idx}
        if len(shapes) != 1:
            continue
        vals = np.stack([flats[i][k] for i in idx])
        w = w_all[idx]
        if w.sum() <= 0:
            w = np.ones(len(idx))
        med = weighted_quantile(vals, 0.5, w)
        p25 = weighted_quantile(vals, 0.25, w)
        p75 = weighted_quantile(vals, 0.75, w)
        out[k] = {"median": np.round(med, 4).tolist(), "p25": np.round(p25, 4).tolist(),
                  "p75": np.round(p75, 4).tolist(), "n": len(idx)}
    return out


def agg_get(agg: dict, key: str, idx: int | None = None, stat: str = "median"):
    e = agg.get(key)
    if e is None:
        return None
    v = e[stat]
    if idx is not None:
        return v[idx] if isinstance(v, list) and len(v) > idx else None
    return v


def _metric(f: dict, key: str, idx):
    v = flatten(f).get(key)
    if v is None:
        return None
    return float(v[idx]) if idx is not None else float(v)


def outlier_report(samples: list[Sample]) -> dict[str, list[str]]:
    """Ảnh mẫu lệch xa phần đông (robust z-score theo MAD > 3.5 ở ≥ 2 chỉ số)."""
    feats = [s.features for s in samples]
    if len(feats) < 4:
        return {}
    flags: dict[str, list[str]] = {}
    for key, idx, floor in CORE_METRICS:
        vals = [_metric(f, key, idx) for f in feats]
        arr = np.array([np.nan if v is None else v for v in vals])
        ok = np.isfinite(arr)
        if ok.sum() < 4:
            continue
        med = np.median(arr[ok])
        mad = 1.4826 * np.median(np.abs(arr[ok] - med))
        z = np.abs(arr - med) / max(mad, floor)
        for s, zi in zip(samples, z):
            if np.isfinite(zi) and zi > 3.5:
                flags.setdefault(s.id, []).append(key + (f"[{idx}]" if idx is not None else ""))
    return {k: v for k, v in flags.items() if len(v) >= 2}


def condition_clusters(samples: list[Sample], thr: float = 0.32) -> list[list[str]]:
    """Gom ảnh mẫu theo vector điều kiện chụp (leader clustering) để phát hiện trộn lẫn hoàn cảnh."""
    clusters: list[tuple[np.ndarray, list[str]]] = []
    for s in samples:
        v = np.array(s.features["conditions"]["vector"], dtype=np.float64)
        best, bd = None, 1e9
        for i, (c, _) in enumerate(clusters):
            d = float(np.linalg.norm(v - c))
            if d < bd:
                best, bd = i, d
        if best is not None and bd <= thr:
            c, ids = clusters[best]
            ids.append(s.id)
            clusters[best] = ((c * (len(ids) - 1) + v) / len(ids), ids)
        else:
            clusters.append((v, [s.id]))
    return [ids for _, ids in clusters]


def confidence_for(n: int, dispersion: float, mixed: bool) -> dict:
    levels = ["rất thấp", "thấp", "trung bình", "cao"]
    lvl = 0 if n < 3 else 1 if n < 6 else 2 if n < 12 else 3
    reasons = [f"{n} ảnh mẫu hợp lệ"]
    if n < 3:
        reasons.append("Một vài ảnh không đủ để học toàn diện một phong cách; kết quả chỉ mang tính tham khảo")
    elif n < 6:
        reasons.append("Nên có ít nhất 6–12 ảnh mẫu thuộc nhiều cảnh khác nhau")
    if dispersion > 1.6 and lvl > 0:
        lvl -= 1
        reasons.append("Các ảnh mẫu khác nhau nhiều về màu/sáng (phong cách chưa nhất quán)")
    if mixed and lvl > 0:
        lvl -= 1
        reasons.append("Ảnh mẫu trộn nhiều điều kiện ánh sáng; engine sẽ ưu tiên ảnh mẫu giống ảnh mới")
    score = min(1.0, n / 12) * (0.8 if dispersion > 1.6 else 1.0) * (0.85 if mixed else 1.0)
    return {"level": levels[lvl], "score": round(score, 3), "n": n, "dispersion": round(dispersion, 3),
            "mixed_conditions": mixed, "reasons": reasons}


def _dispersion(agg: dict) -> float:
    """Độ phân tán trung bình: IQR chuẩn hoá theo sàn của từng chỉ số cốt lõi."""
    vals = []
    for key, idx, floor in CORE_METRICS:
        p25, p75 = agg_get(agg, key, idx, "p25"), agg_get(agg, key, idx, "p75")
        if p25 is not None and p75 is not None:
            vals.append(abs(p75 - p25) / (2 * floor))
    return float(np.mean(vals)) if vals else 0.0


def recommended_from(agg: dict) -> dict:
    """Mục tiêu chỉnh sửa đọc được (editable parameters) từ đặc trưng tổng hợp."""
    g = lambda k, i=None: agg_get(agg, k, i)  # noqa: E731
    rec = {
        "tone_L_percentiles": g("light.L_pct"),
        "contrast_L_std": g("light.L_std"),
        "local_contrast": g("light.local_contrast"),
        "neutral_ab": [g("color.neutral.a"), g("color.neutral.b")],
        "grading": {z: [g(f"color.grading.{z}.a"), g(f"color.grading.{z}.b")] for z in ("shadows", "midtones", "highlights")},
        "chroma_mean": g("color.chroma_mean"),
        "colorfulness": g("color.colorfulness"),
        "skin_Lab": [g("skin.L"), g("skin.a"), g("skin.b")] if g("skin.L") is not None else None,
        "green_hue_chroma_L": [g("regions.green.hue"), g("regions.green.chroma"), g("regions.green.L")]
        if g("regions.green.hue") is not None else None,
        "sky_hue_chroma_L": [g("regions.sky.hue"), g("regions.sky.chroma"), g("regions.sky.L")]
        if g("regions.sky.hue") is not None else None,
        "white_Lab": [g("regions.white.L"), g("regions.white.a"), g("regions.white.b")]
        if g("regions.white.L") is not None else None,
        "micro_contrast": g("detail.micro_contrast"),
        "noise_sigma": g("detail.noise_sigma"),
    }
    return rec


def build_profile(p: StyleProfile) -> StyleProfile:
    """Tính lại aggregate / recommended / độ tin cậy / cảnh báo từ các ảnh mẫu đã phân tích."""
    usable = p.usable_samples()
    p.warnings = []
    p.updated_at = now_iso()
    p.analyzer_version = ANALYZER_VERSION
    if not p.samples:
        p.status, p.aggregate, p.recommended, p.confidence = "empty", {}, {}, {}
        return p
    if not usable:
        p.status, p.aggregate, p.recommended = "needs_analysis", {}, {}
        p.confidence = confidence_for(0, 0, False)
        p.warnings.append("Chưa có ảnh mẫu nào được phân tích thành công.")
        return p
    outliers = outlier_report(usable)
    feats = [s.features for s in usable]
    p.aggregate = aggregate(feats)
    p.recommended = recommended_from(p.aggregate)
    clusters = condition_clusters(usable)
    big = [c for c in clusters if len(c) >= max(2, 0.2 * len(usable))]
    mixed = len(big) >= 2
    p.confidence = confidence_for(len(usable), _dispersion(p.aggregate), mixed)
    p.confidence["condition_groups"] = [len(c) for c in clusters]
    p.confidence["outliers"] = outliers
    if outliers:
        p.warnings.append(f"{len(outliers)} ảnh mẫu lệch nhiều so với phần còn lại – kiểm tra và loại nếu không đúng phong cách.")
    if mixed:
        p.warnings.append(f"Ảnh mẫu thuộc {len(big)} nhóm điều kiện ánh sáng khác nhau. Cân nhắc tách thành hồ sơ riêng "
                          "(ví dụ ngoài trời / trong nhà tungsten).")
    skin_n = sum(1 for s in usable if s.features["skin"].get("reliable"))
    if skin_n == 0:
        p.warnings.append("Không có ảnh mẫu nào phát hiện được khuôn mặt -> tông da chỉ học từ luật màu, sẽ áp dụng rất nhẹ.")
    p.confidence["skin_samples"] = skin_n
    if any(s.status == "missing" for s in usable):
        p.warnings.append("Một số ảnh mẫu đã bị di chuyển/xoá; đặc trưng cũ vẫn được dùng nhưng không phân tích lại được.")
    stale = [s for s in p.samples if s.features is not None and s.analyzer_version != ANALYZER_VERSION]
    if stale:
        p.warnings.append(f"{len(stale)} ảnh mẫu được phân tích bằng thuật toán cũ – hãy bấm Phân tích lại.")
    if len(usable) < 3:
        p.warnings.insert(0, "Độ tin cậy rất thấp: 1–2 ảnh mẫu KHÔNG đủ để học toàn diện một phong cách.")
    p.status = "ready"
    p.error = None
    return p


def condition_weights(samples: list[Sample], target_vec: list[float], sigma: float = 0.3) -> np.ndarray:
    """Trọng số Gauss theo khoảng cách điều kiện chụp giữa ảnh mới và từng ảnh mẫu."""
    t = np.asarray(target_vec, dtype=np.float64)
    d = np.array([np.linalg.norm(np.asarray(s.features["conditions"]["vector"]) - t) for s in samples])
    return np.exp(-(d ** 2) / (2 * sigma ** 2))
