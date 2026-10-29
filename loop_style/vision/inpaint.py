"""Inpainting (lấp vùng bị xoá).

- "opencv": Telea (cv2.inpaint) – truyền thống, nhanh, tốt cho vùng mảnh (tóc con, dây, vết nhỏ); vùng lớn bị nhoè.
- "lama": LaMa big-lama (mô hình AI, Apache-2.0, TorchScript) chạy bằng torch có sẵn trên MPS, lỗi thì CPU. Chỉ chạy
  trên vùng cắt quanh mặt nạ, thu về ≤ LAMA_SIDE px để giới hạn RAM; kết quả phóng lại và trộn có viền mềm.
- "auto": LaMa cho vùng lớn nếu có mô hình, Telea cho vùng mảnh/nhỏ.
Ảnh vào không bị sửa; ngoài mặt nạ (đã nới viền mềm) pixel giữ nguyên tuyệt đối.
"""
from __future__ import annotations

import logging
import threading

import cv2
import numpy as np

from ..config import models_dirs

log = logging.getLogger(__name__)
LAMA_FILE = "big-lama.pt"
LAMA_SIDE = 1024
_lock = threading.Lock()
_model = {"net": None, "device": None}


def lama_path():
    for d in models_dirs():
        p = d / LAMA_FILE
        if p.is_file() and p.stat().st_size > 100_000_000:
            return p
    return None


def lama_available() -> bool:
    if lama_path() is None:
        return False
    try:
        import torch  # noqa: F401
    except Exception:
        return False
    return True


def _load():
    import torch
    if _model["net"] is None:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", FutureWarning)   # torch báo jit.load sẽ ngừng hỗ trợ – vẫn chạy bình thường
            net = torch.jit.load(str(lama_path()), map_location="cpu")
        net.eval()
        dev = "cpu"
        if torch.backends.mps.is_available():
            try:
                net = net.to("mps")
                dev = "mps"
            except Exception as e:  # pragma: no cover - phụ thuộc máy
                log.warning("LaMa không chạy được trên MPS (%s) – dùng CPU", e)
        _model.update(net=net, device=dev)
    return _model["net"], _model["device"]


def _lama_run(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """img float RGB [0,1] (h,w,3), mask {0,1} (h,w); h, w bội số của 8."""
    import torch
    with _lock:
        net, dev = _load()
        t_img = torch.from_numpy(np.ascontiguousarray(img.transpose(2, 0, 1)))[None].float()
        t_mask = torch.from_numpy(np.ascontiguousarray(mask[None, None])).float()
        try:
            with torch.no_grad():
                out = net(t_img.to(dev), t_mask.to(dev))
        except Exception as e:
            if dev == "cpu":
                raise
            log.warning("LaMa lỗi trên %s (%s) – chạy lại trên CPU", dev, e)
            _model.update(net=net.to("cpu"), device="cpu")
            with torch.no_grad():
                out = _model["net"](t_img, t_mask)
        res = out[0].permute(1, 2, 0).float().cpu().numpy()
    return np.clip(res, 0, 1).astype(np.float32)


def _telea(img: np.ndarray, mask_u8: np.ndarray, radius: float) -> np.ndarray:
    r = max(2.0, radius)
    # cv2.inpaint với float32 cho kết quả sai trên OpenCV 5 -> dùng 16-bit từng kênh (giữ độ chính xác ~1/65535)
    u16 = (np.clip(img, 0, 1) * 65535 + 0.5).astype(np.uint16)
    return np.dstack([cv2.inpaint(np.ascontiguousarray(u16[..., c]), mask_u8, r, cv2.INPAINT_TELEA)
                      for c in range(3)]).astype(np.float32) / 65535.0


def choose_method(mask: np.ndarray, method: str = "auto") -> str:
    if method in ("opencv", "lama"):
        return "lama" if method == "lama" and lama_available() else "opencv"
    if not lama_available():
        return "opencv"
    m = (mask > 0.5).astype(np.uint8)
    if m.sum() == 0:
        return "opencv"
    # vùng mảnh: phần lớn pixel nằm sát biên (khoảng cách tới biên nhỏ) -> Telea đủ tốt
    dist = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    thick = float(np.percentile(dist[m > 0], 90))
    return "opencv" if thick < 0.004 * max(mask.shape) + 2 else "lama"


def inpaint(rgb: np.ndarray, mask: np.ndarray, method: str = "auto", feather: float | None = None) -> np.ndarray:
    """Lấp vùng mask (>0.5) trong rgb. Trả về mảng mới."""
    out = np.array(rgb, dtype=np.float32, copy=True)
    m = (mask > 0.5).astype(np.uint8)
    if m.sum() == 0:
        return out
    h, w = m.shape
    side = max(h, w)
    method = choose_method(mask, method)
    ys, xs = np.nonzero(m)
    by0, by1, bx0, bx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    pad = int(max(32, 0.6 * max(by1 - by0, bx1 - bx0), 0.02 * side))
    y0, y1, x0, x1 = max(0, by0 - pad), min(h, by1 + pad), max(0, bx0 - pad), min(w, bx1 + pad)
    crop, cm = out[y0:y1, x0:x1], m[y0:y1, x0:x1]
    feather = feather if feather is not None else max(1.0, 0.0015 * side)
    grow = cv2.dilate(cm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=max(1, int(feather)))
    if method == "lama":
        ch, cw = crop.shape[:2]
        s = min(1.0, LAMA_SIDE / max(ch, cw))
        sw, sh = max(8, int(round(cw * s / 8)) * 8), max(8, int(round(ch * s / 8)) * 8)
        small = cv2.resize(crop, (sw, sh), interpolation=cv2.INTER_AREA)
        sm = (cv2.resize(grow.astype(np.float32), (sw, sh), interpolation=cv2.INTER_LINEAR) > 0.01).astype(np.float32)
        res_small = _lama_run(small, sm)
        res = cv2.resize(res_small, (cw, ch), interpolation=cv2.INTER_CUBIC)
        if s < 1:
            # vùng lấp được phóng lên nên mịn hơn xung quanh -> thêm hạt nhiễu cùng mức với vùng lân cận
            ring = (cv2.dilate(grow, np.ones((9, 9), np.uint8)) > 0) & (grow == 0)
            if ring.sum() > 50:
                hp = crop - cv2.GaussianBlur(crop, (0, 0), 1.0)
                sigma = hp[ring].std(axis=0)
                rng = np.random.default_rng(int(cm.sum()) % 2**32)
                res = res + rng.normal(0, 1, res.shape).astype(np.float32) * sigma * 0.8
    else:
        res = _telea(crop, grow, 3 * feather + 2)
    alpha = cv2.GaussianBlur(grow.astype(np.float32), (0, 0), feather)
    alpha = np.maximum(alpha, cm.astype(np.float32))[..., None]
    blended = crop + (np.clip(res, 0, 1) - crop) * alpha
    out[y0:y1, x0:x1] = np.where(alpha > 1e-3, blended, crop)
    return out
