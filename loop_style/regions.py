"""Phát hiện khuôn mặt và các vùng quan trọng (da, lá xanh, bầu trời, vùng trắng, vùng trung tính).

- Khuôn mặt: YuNet (mô hình AI – OpenCV DNN, chạy offline) nếu có file mô hình; nếu không có thì dùng
  Haar cascade cổ điển của OpenCV (độ chính xác thấp hơn) và ghi rõ phương pháp vào kết quả.
- Vùng da: mô hình màu da ĐƯỢC ƯỚC LƯỢNG TỪ CHÍNH KHUÔN MẶT trong ảnh (Mahalanobis trên a*b*), giao với
  luật màu da YCrCb. Không có mặt -> chỉ dùng luật màu và đánh dấu độ tin cậy thấp.
- Lá xanh / trời / vùng trắng: phân ngưỡng mềm trên Lab (xử lý ảnh truyền thống, không phải AI).
Mọi mặt nạ là float32 trong [0,1], cùng kích thước ảnh đầu vào.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field

import cv2
import numpy as np

from .config import models_dirs

log = logging.getLogger(__name__)
YUNET_FILE = "face_detection_yunet_2023mar.onnx"
_local = threading.local()


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """float32 RGB [0,1] -> Lab (L 0..100, a/b xấp xỉ -128..127)."""
    return cv2.cvtColor(np.ascontiguousarray(rgb, dtype=np.float32), cv2.COLOR_RGB2Lab)


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(np.ascontiguousarray(lab, dtype=np.float32), cv2.COLOR_Lab2RGB)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def zone_weights(L: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Trọng số mềm vùng tối / trung tính / sáng theo L* (tổng = 1 tại mọi điểm)."""
    sh = 1.0 - smoothstep(18.0, 45.0, L)
    hi = smoothstep(55.0, 82.0, L)
    mid = np.clip(1.0 - sh - hi, 0.0, 1.0)
    return sh.astype(np.float32), mid.astype(np.float32), hi.astype(np.float32)


def _yunet_path():
    for d in models_dirs():
        p = d / YUNET_FILE
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def face_method() -> str:
    return "yunet" if _yunet_path() is not None else "haar"


def detect_faces(rgb: np.ndarray, max_side: int = 1600) -> tuple[list[tuple[int, int, int, int]], str]:
    """Trả về (danh sách bbox (x, y, w, h) theo pixel của `rgb`, phương pháp)."""
    u8 = (np.clip(rgb, 0, 1) * 255).astype(np.uint8) if rgb.dtype != np.uint8 else rgb
    h, w = u8.shape[:2]
    s = min(1.0, max_side / max(h, w))
    small = cv2.resize(u8, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else u8
    bgr = cv2.cvtColor(small, cv2.COLOR_RGB2BGR)
    out = []
    path = _yunet_path()
    method = "yunet" if path else "haar"
    try:
        if path:
            det = getattr(_local, "yunet", None)
            if det is None:
                det = cv2.FaceDetectorYN.create(str(path), "", (320, 320), 0.75, 0.3, 5000)
                _local.yunet = det
            det.setInputSize((bgr.shape[1], bgr.shape[0]))
            _, faces = det.detect(bgr)
            if faces is not None:
                for f in faces:
                    out.append(tuple(int(v / s) for v in f[:4]))
        else:
            casc = getattr(_local, "haar", None)
            if casc is None:
                casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
                _local.haar = casc
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            for (x, y, fw, fh) in casc.detectMultiScale(gray, 1.1, 6, minSize=(24, 24)):
                out.append((int(x / s), int(y / s), int(fw / s), int(fh / s)))
    except Exception as e:
        log.warning("Phát hiện khuôn mặt lỗi (%s): %s", method, e)
        return [], method + "-error"
    out = [b for b in out if b[2] >= 12 and b[3] >= 12]
    out.sort(key=lambda b: b[2] * b[3], reverse=True)
    return out[:20], method


def _skin_rule(rgb: np.ndarray) -> np.ndarray:
    """Luật màu da cổ điển (YCrCb + HSV), trả về mặt nạ bool. Bao trùm nhiều tông da châu Á."""
    u8 = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    ycc = cv2.cvtColor(u8, cv2.COLOR_RGB2YCrCb)
    cr, cb, y = ycc[..., 1], ycc[..., 2], ycc[..., 0]
    hsv = cv2.cvtColor(u8, cv2.COLOR_RGB2HSV)
    hue, sat = hsv[..., 0].astype(np.int16) * 2, hsv[..., 1]
    return ((cr >= 133) & (cr <= 180) & (cb >= 77) & (cb <= 135) & (y > 40)
            & ((hue <= 50) | (hue >= 340)) & (sat >= 20) & (sat <= 190))


@dataclass
class RegionMasks:
    skin: np.ndarray
    green: np.ndarray
    sky: np.ndarray
    white: np.ndarray
    neutral: np.ndarray
    faces: list = field(default_factory=list)
    face_method: str = "none"
    skin_from_faces: bool = False     # True: mô hình da lấy từ khuôn mặt thật -> tin cậy hơn

    def resized(self, w: int, h: int) -> "RegionMasks":
        def r(m):
            return cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
        sx = w / self.skin.shape[1]
        sy = h / self.skin.shape[0]
        faces = [(int(x * sx), int(y * sy), int(fw * sx), int(fh * sy)) for x, y, fw, fh in self.faces]
        return RegionMasks(r(self.skin), r(self.green), r(self.sky), r(self.white), r(self.neutral), faces,
                           self.face_method, self.skin_from_faces)


def _feather(m: np.ndarray, side: int) -> np.ndarray:
    k = max(3, int(side * 0.006) | 1)
    return cv2.GaussianBlur(m.astype(np.float32), (k, k), 0)


def compute_masks(rgb: np.ndarray, lab: np.ndarray | None = None, detect: bool = True) -> RegionMasks:
    """rgb: ảnh phân tích (cạnh dài ~1024–1600)."""
    if lab is None:
        lab = rgb_to_lab(rgb)
    h, w = rgb.shape[:2]
    side = max(h, w)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    chroma = np.hypot(a, b)
    hue = (np.degrees(np.arctan2(b, a)) + 360.0) % 360.0
    faces, method = (detect_faces(rgb) if detect else ([], "none"))

    rule = _skin_rule(rgb)
    skin = rule.astype(np.float32)
    from_faces = False
    if faces:
        # Lấy mẫu màu da ở phần trung tâm khuôn mặt (tránh tóc, nền), học phân bố a*b*L* riêng cho ảnh này
        samp_u8 = np.zeros((h, w), np.uint8)
        for x, y, fw, fh in faces:
            cx, cy = x + fw // 2, y + int(fh * 0.55)
            cv2.ellipse(samp_u8, (cx, cy), (max(2, int(fw * 0.3)), max(2, int(fh * 0.3))), 0, 0, 360, 1, -1)
        samp = samp_u8.astype(bool) & rule
        if samp.sum() >= 30:
            X = np.stack([a[samp], b[samp], L[samp] * 0.5], axis=1).astype(np.float64)
            mu = X.mean(axis=0)
            cov = np.cov(X, rowvar=False) + np.eye(3) * 4.0
            inv = np.linalg.inv(cov)
            D = np.stack([a, b, L * 0.5], axis=-1).reshape(-1, 3) - mu
            d2 = np.einsum("ij,jk,ik->i", D, inv, D).reshape(h, w)
            skin = (1.0 - smoothstep(6.0, 14.0, d2)) * (rule | (d2 < 4.0))
            from_faces = True
    skin = _feather(skin, side)

    green = smoothstep(8.0, 16.0, chroma) * (((hue >= 95) & (hue <= 170)).astype(np.float32)) * smoothstep(12, 22, L)
    green = _feather(green * (1 - skin), side)

    yy = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None]
    sky = (smoothstep(5.0, 12.0, chroma) * ((hue >= 205) & (hue <= 290)).astype(np.float32)
           * smoothstep(40.0, 60.0, L) * smoothstep(0.25, 0.6, yy))
    sky = _feather(sky, side)

    white = smoothstep(75.0, 86.0, L) * (1.0 - smoothstep(8.0, 16.0, chroma)) * (1 - skin)
    white = _feather(white, side)

    neutral = ((chroma < 10) & (L > 20) & (L < 92)).astype(np.float32) * (1 - skin)
    return RegionMasks(skin.astype(np.float32), green.astype(np.float32), sky.astype(np.float32),
                       white.astype(np.float32), neutral.astype(np.float32), faces, method, from_faces)
