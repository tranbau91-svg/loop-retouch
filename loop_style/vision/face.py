"""Landmark khuôn mặt 478 điểm (MediaPipe Face Landmarker – mô hình AI chạy offline trên CPU).

Để bắt được cả khuôn mặt nhỏ trong ảnh toàn thân/ảnh nhóm: YuNet tìm vị trí mặt trên toàn ảnh, sau đó Face
Landmarker chạy trên vùng cắt vuông quanh từng mặt; toạ độ được quy về toàn ảnh và CHUẨN HOÁ 0..1 để dùng lại ở mọi
độ phân giải (preview/export). Không có YuNet thì chạy Face Landmarker trực tiếp trên toàn ảnh.
Danh sách chỉ số landmark dưới đây đã được đối chiếu với FaceLandmarksConnections của MediaPipe.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

import cv2
import numpy as np

from ..config import models_dirs
from ..regions import detect_faces as yunet_faces
from ..regions import face_method

log = logging.getLogger(__name__)

FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176,
             149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
LIPS_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
LIPS_INNER = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
RIGHT_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]   # mắt phải người (bên trái ảnh)
LEFT_EYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]
RIGHT_BROW = [46, 53, 52, 65, 55, 107, 66, 105, 63, 70]
LEFT_BROW = [276, 283, 282, 295, 285, 336, 296, 334, 293, 300]
RIGHT_LOWER_LID = [33, 7, 163, 144, 145, 153, 154, 155, 133]
LEFT_LOWER_LID = [263, 249, 390, 373, 374, 380, 381, 382, 362]
RIGHT_IRIS, LEFT_IRIS = [469, 470, 471, 472], [474, 475, 476, 477]
RIGHT_IRIS_C, LEFT_IRIS_C = 468, 473
CHEEK_R, CHEEK_L, FOREHEAD, CHIN, NOSE_TIP = 50, 280, 151, 152, 1
FACE_SIDE_R, FACE_SIDE_L = 234, 454
NOSE_WING_R, NOSE_WING_L = 129, 358
JAW_R = [132, 58, 172, 136, 150, 149, 176, 148]      # đường hàm phía phải người (ảnh trái), từ tai xuống cằm
JAW_L = [361, 288, 397, 365, 379, 378, 400, 377]
N_LANDMARKS = 478
TASK_FILE = "face_landmarker.task"

_local = threading.local()


def model_path():
    for d in models_dirs():
        p = d / TASK_FILE
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def available() -> bool:
    try:
        import mediapipe  # noqa: F401
    except Exception:
        return False
    return model_path() is not None


@dataclass
class Face:
    """Một khuôn mặt: landmark chuẩn hoá (478, 2) theo (x/w, y/h) của ảnh đã phân tích."""
    pts: np.ndarray
    score: float = 1.0

    def px(self, w: int, h: int) -> np.ndarray:
        return (self.pts * np.array([w, h], np.float32)).astype(np.float32)

    def width_px(self, w: int, h: int) -> float:
        p = self.px(w, h)
        return float(np.linalg.norm(p[FACE_SIDE_L] - p[FACE_SIDE_R]))

    def bbox_px(self, w: int, h: int, pad: float = 0.25) -> tuple[int, int, int, int]:
        p = self.px(w, h)
        x0, y0 = p.min(0)
        x1, y1 = p.max(0)
        fw, fh = x1 - x0, y1 - y0
        x0, x1 = x0 - fw * pad, x1 + fw * pad
        y0, y1 = y0 - fh * (pad + 0.15), y1 + fh * pad      # thêm phía trên cho trán
        return (int(max(0, np.floor(x0))), int(max(0, np.floor(y0))), int(min(w, np.ceil(x1))), int(min(h, np.ceil(y1))))

    def to_list(self) -> list:
        return self.pts.round(6).tolist()


def _landmarker():
    lm = getattr(_local, "lm", None)
    if lm is None:
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision as mp_vision
        opts = mp_vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model_path().read_bytes()),
            running_mode=mp_vision.RunningMode.IMAGE, num_faces=1,
            min_face_detection_confidence=0.3, min_face_presence_confidence=0.3)
        lm = mp_vision.FaceLandmarker.create_from_options(opts)
        _local.lm = lm
    return lm


def _run(u8: np.ndarray) -> list[np.ndarray]:
    import mediapipe as mp
    res = _landmarker().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(u8)))
    out = []
    for lms in res.face_landmarks or []:
        if len(lms) >= N_LANDMARKS:
            out.append(np.array([[p.x, p.y] for p in lms[:N_LANDMARKS]], np.float32))
    return out


def detect(rgb: np.ndarray, max_faces: int = 8, min_face_px: int = 40) -> list[Face]:
    """rgb float [0,1]. Trả về các khuôn mặt (lớn trước), bỏ mặt nhỏ hơn min_face_px (không đủ chi tiết để retouch)."""
    if not available():
        return []
    h, w = rgb.shape[:2]
    u8 = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    faces: list[Face] = []
    boxes = []
    if face_method() == "yunet":
        boxes, _ = yunet_faces(rgb)
    if boxes:
        for (x, y, bw, bh) in boxes[:max_faces]:
            if bw < min_face_px:
                continue
            cx, cy = x + bw / 2, y + bh / 2
            side = int(max(bw, bh) * 2.0)
            x0, y0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
            x1, y1 = int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
            crop = u8[y0:y1, x0:x1]
            if crop.size == 0:
                continue
            s = 512 / max(crop.shape[:2])
            if s < 1:
                crop = cv2.resize(crop, (round(crop.shape[1] * s), round(crop.shape[0] * s)), interpolation=cv2.INTER_AREA)
            for pts in _run(crop):
                pts = pts * np.array([(x1 - x0) / w, (y1 - y0) / h], np.float32) + np.array([x0 / w, y0 / h], np.float32)
                faces.append(Face(pts))
                break
    else:
        s = min(1.0, 1600 / max(h, w))
        small = cv2.resize(u8, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else u8
        faces = [Face(p) for p in _run(small)]
    faces = [f for f in faces if f.width_px(w, h) >= min_face_px]
    faces.sort(key=lambda f: -f.width_px(w, h))
    return faces[:max_faces]


# ----------------------------------------------------------------------------- mặt nạ
def poly_mask(shape_hw: tuple[int, int], pts_px: np.ndarray, idx: list[int], offset=(0, 0)) -> np.ndarray:
    m = np.zeros(shape_hw, np.uint8)
    poly = (pts_px[idx] - np.array(offset, np.float32)).round().astype(np.int32)
    cv2.fillPoly(m, [poly], 1, lineType=cv2.LINE_AA)
    return m.astype(np.float32)


def dilate(m: np.ndarray, r: float) -> np.ndarray:
    r = int(round(r))
    if r < 1:
        return m
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    return cv2.dilate(m, k)


def feather(m: np.ndarray, sigma: float) -> np.ndarray:
    if sigma < 0.5:
        return m
    return cv2.GaussianBlur(m, (0, 0), sigma)


def detect_cached(rgb: np.ndarray, ctx=None) -> list[Face]:
    """detect() có cache trong phiên: các bước chỉ đổi màu (da, phong cách…) không làm thay đổi vị trí khuôn mặt nên
    dùng lại kết quả; khoá cache là ảnh thu nhỏ 32×32 lượng tử hoá (đổi hình học -> khoá khác -> phát hiện lại)."""
    if ctx is None:
        return detect(rgb)
    small = cv2.resize(cv2.cvtColor(np.ascontiguousarray(rgb, dtype=np.float32), cv2.COLOR_RGB2GRAY), (32, 32),
                       interpolation=cv2.INTER_AREA)
    key = (rgb.shape[:2], ((small * 12).astype(np.uint8)).tobytes())
    cache = ctx.shared.setdefault("faces", {})
    if key not in cache:
        if len(cache) > 16:
            cache.clear()
        cache[key] = detect(rgb)
    return cache[key]
