"""Biến dạng ảnh cục bộ (liquify) bằng trường dịch chuyển giải tích + cv2.remap.

Trường dịch chuyển là ánh xạ NGƯỢC: pixel đầu ra tại x lấy mẫu từ ảnh nguồn tại x + D(x). D được định nghĩa giải tích
qua các "kernel" có toạ độ chuẩn hoá theo bề rộng ảnh -> tính lại chính xác ở mọi độ phân giải (preview = export).
Chỉ vùng ROI được remap; ngoài ROI (và nơi D = 0) pixel giữ nguyên tuyệt đối.
Chống gập ảnh: kiểm tra định thức Jacobian của x -> x + D(x); nếu < MIN_JACOBIAN thì thu nhỏ biên độ.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

MIN_JACOBIAN = 0.35


@dataclass
class Translate:
    """Kéo vùng quanh `center` theo vector `v` (đầu ra), hạt nhân Gauss bán kính `sigma`. Đơn vị: bề rộng ảnh."""
    center: tuple[float, float]
    v: tuple[float, float]
    sigma: float


@dataclass
class Radial:
    """Phóng to (amount > 0) / thu nhỏ (amount < 0) vùng tròn bán kính `radius` quanh `center`."""
    center: tuple[float, float]
    radius: float
    amount: float


@dataclass
class Field:
    kernels: list = field(default_factory=list)
    roi: tuple[float, float, float, float] | None = None   # (x0, y0, x1, y1) chuẩn hoá theo (w, h)
    scale: float = 1.0                                     # hệ số an toàn sau kiểm tra gập ảnh

    def is_empty(self) -> bool:
        return not self.kernels or self.scale <= 0

    def eval(self, xs: np.ndarray, ys: np.ndarray, W: int) -> tuple[np.ndarray, np.ndarray]:
        """xs, ys: toạ độ pixel (lưới). Trả về (dx, dy) pixel – dịch chuyển ngược."""
        dx = np.zeros(np.broadcast(xs, ys).shape, np.float32)
        dy = np.zeros_like(dx)
        acc_w = np.zeros_like(dx)
        tx = np.zeros_like(dx)
        ty = np.zeros_like(dx)
        for k in self.kernels:
            cx, cy = k.center[0] * W, k.center[1] * W
            if isinstance(k, Translate):
                s = k.sigma * W
                # hạt nhân đặt ở VỊ TRÍ ĐÍCH (center + v) -> điểm tâm được đưa tới đúng center + v
                ex, ey = cx + k.v[0] * W, cy + k.v[1] * W
                g = np.exp(-((xs - ex) ** 2 + (ys - ey) ** 2) / (2 * s * s)).astype(np.float32)
                tx -= g * (k.v[0] * W)
                ty -= g * (k.v[1] * W)
                acc_w += g
            elif isinstance(k, Radial):
                R = k.radius * W
                rx, ry = xs - cx, ys - cy
                r2 = (rx * rx + ry * ry) / (R * R)
                f = np.where(r2 < 1, (1 - r2) ** 2, 0).astype(np.float32) * k.amount
                dx -= rx * f
                dy -= ry * f
        # các kernel tịnh tiến chồng nhau được chuẩn hoá để không cộng dồn quá biên độ
        norm = np.maximum(1.0, acc_w)
        dx += tx / norm
        dy += ty / norm
        return dx * self.scale, dy * self.scale

    def roi_px(self, w: int, h: int) -> tuple[int, int, int, int]:
        if self.roi is None:
            return 0, 0, w, h
        x0, y0, x1, y1 = self.roi
        return (max(0, int(np.floor(x0 * w))), max(0, int(np.floor(y0 * h))),
                min(w, int(np.ceil(x1 * w))), min(h, int(np.ceil(y1 * h))))


def min_jacobian(f: Field, w: int, h: int, step: int = 4) -> float:
    x0, y0, x1, y1 = f.roi_px(w, h)
    if x1 - x0 < 3 * step or y1 - y0 < 3 * step:
        return 1.0
    ys, xs = np.mgrid[y0:y1:step, x0:x1:step].astype(np.float32)
    dx, dy = f.eval(xs, ys, w)
    dxx = np.gradient(dx, step, axis=1)
    dxy = np.gradient(dx, step, axis=0)
    dyx = np.gradient(dy, step, axis=1)
    dyy = np.gradient(dy, step, axis=0)
    det = (1 + dxx) * (1 + dyy) - dxy * dyx
    return float(det.min())


def make_safe(f: Field, w: int, h: int) -> Field:
    """Giảm biên độ tới khi ánh xạ không gập (định thức Jacobian ≥ MIN_JACOBIAN)."""
    for _ in range(12):
        if min_jacobian(f, w, h) >= MIN_JACOBIAN:
            break
        f.scale *= 0.8
    return f


def apply_field(rgb: np.ndarray, f: Field, rows: int = 512) -> np.ndarray:
    """Remap vùng ROI theo trường dịch chuyển; trả về mảng mới, ảnh vào không bị sửa."""
    out = np.array(rgb, dtype=np.float32, copy=True)
    if f.is_empty():
        return out
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = f.roi_px(w, h)
    if x1 <= x0 or y1 <= y0:
        return out
    src = np.ascontiguousarray(rgb, dtype=np.float32)
    xs = np.arange(x0, x1, dtype=np.float32)[None, :]
    for ya in range(y0, y1, rows):
        yb = min(y1, ya + rows)
        ys = np.arange(ya, yb, dtype=np.float32)[:, None]
        dx, dy = f.eval(xs, ys, w)
        if not (np.any(dx) or np.any(dy)):
            continue
        mx = (xs + dx).astype(np.float32)
        my = (ys + dy).astype(np.float32)
        warped = cv2.remap(src, mx, my, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        moved = (np.abs(dx) > 1e-3) | (np.abs(dy) > 1e-3)
        out[ya:yb, x0:x1] = np.where(moved[..., None], np.clip(warped, 0, 1), out[ya:yb, x0:x1])
    return out
