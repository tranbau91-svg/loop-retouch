"""Tư thế cơ thể (MediaPipe Pose Landmarker, 33 điểm + mặt nạ từng người) và phân vùng người
(MediaPipe Selfie Multiclass: nền / tóc / da người / da mặt / quần áo / phụ kiện). Mô hình AI chạy offline trên CPU.
Kết quả chuẩn hoá 0..1 để dùng lại ở mọi độ phân giải."""
from __future__ import annotations

import threading
from dataclasses import dataclass

import cv2
import numpy as np

from ..config import models_dirs

POSE_FILE = "pose_landmarker_heavy.task"
SEG_FILE = "selfie_multiclass_256x256.tflite"
NOSE, L_SH, R_SH, L_EL, R_EL, L_WR, R_WR = 0, 11, 12, 13, 14, 15, 16
L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANK, R_ANK = 23, 24, 25, 26, 27, 28
FEET = [29, 30, 31, 32]
SEG_CLASSES = {"background": 0, "hair": 1, "body_skin": 2, "face_skin": 3, "clothes": 4, "others": 5}
_local = threading.local()


def _find(name: str):
    for d in models_dirs():
        p = d / name
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def pose_available() -> bool:
    return _find(POSE_FILE) is not None


def seg_available() -> bool:
    return _find(SEG_FILE) is not None


@dataclass
class Person:
    pts: np.ndarray          # (33, 2) chuẩn hoá (x/w, y/h)
    vis: np.ndarray          # (33,) độ tin cậy hiển thị
    mask: np.ndarray | None  # mặt nạ người (float32, độ phân giải thấp, cùng tỉ lệ khung ảnh)

    def px(self, w, h):
        return self.pts * np.array([w, h], np.float32)

    def area(self) -> float:
        return float(self.mask.mean()) if self.mask is not None else 0.0

    def mask_at(self, w, h) -> np.ndarray:
        if self.mask is None:
            return np.zeros((h, w), np.float32)
        return cv2.resize(self.mask, (w, h), interpolation=cv2.INTER_LINEAR)


def _pose():
    lm = getattr(_local, "pose", None)
    if lm is None:
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision as mp_vision
        opts = mp_vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=_find(POSE_FILE).read_bytes()),
            running_mode=mp_vision.RunningMode.IMAGE, num_poses=4, min_pose_detection_confidence=0.4,
            min_pose_presence_confidence=0.4, output_segmentation_masks=True)
        lm = mp_vision.PoseLandmarker.create_from_options(opts)
        _local.pose = lm
    return lm


def _run_pose(u8: np.ndarray):
    import mediapipe as mp
    res = _pose().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(u8)))
    out = []
    masks = res.segmentation_masks or []
    for i, lms in enumerate(res.pose_landmarks or []):
        pts = np.array([[p.x, p.y] for p in lms], np.float32)
        vis = np.array([getattr(p, "visibility", 1.0) or 0.0 for p in lms], np.float32)
        m = None
        if i < len(masks):
            m = masks[i].numpy_view().astype(np.float32)
            m = m[..., 0] if m.ndim == 3 else m
        out.append((pts, vis, m))
    return out


MASK_SIDE = 512


def _to_full(pts, vis, m, box, w, h) -> Person:
    """Đưa kết quả trên vùng cắt (x0, y0, x1, y1 pixel) về toạ độ chuẩn hoá toàn ảnh."""
    x0, y0, x1, y1 = box
    full_pts = pts * np.array([(x1 - x0) / w, (y1 - y0) / h], np.float32) + np.array([x0 / w, y0 / h], np.float32)
    s = MASK_SIDE / max(h, w)
    mw, mh = max(1, round(w * s)), max(1, round(h * s))
    full = np.zeros((mh, mw), np.float32)
    if m is not None:
        bx0, by0 = int(round(x0 * s)), int(round(y0 * s))
        bx1, by1 = max(bx0 + 1, int(round(x1 * s))), max(by0 + 1, int(round(y1 * s)))
        full[by0:by1, bx0:bx1] = cv2.resize(m, (bx1 - bx0, by1 - by0), interpolation=cv2.INTER_AREA)[:mh - by0, :mw - bx0]
    return Person(full_pts, vis, full)


def detect_people(rgb: np.ndarray, max_side: int = 1280) -> list[Person]:
    """Người trong ảnh, lớn trước. rgb float [0,1].
    Pose Landmarker chạy trên toàn ảnh; người nhỏ trong khung rộng (ảnh toàn cảnh tiệc cưới) thường bị bỏ sót, nên với
    mỗi khuôn mặt YuNet tìm được mà chưa thuộc người nào, chạy lại trên vùng cắt quanh thân người đó."""
    if not pose_available():
        return []
    h, w = rgb.shape[:2]
    u8 = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    s = min(1.0, max_side / max(h, w))
    small = cv2.resize(u8, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else u8
    people = [_to_full(pts, vis, m, (0, 0, w, h), w, h) for pts, vis, m in _run_pose(small)]
    try:
        from ..regions import detect_faces, face_method
        faces = detect_faces(rgb)[0] if face_method() == "yunet" else []
    except Exception:
        faces = []
    for (fx, fy, fw, fh) in faces[:4]:
        cx, cy = (fx + fw / 2) / w, (fy + fh / 2) / h
        if any(np.linalg.norm(p.pts[NOSE] - [cx, cy]) * w < 1.5 * fw for p in people):
            continue      # khuôn mặt này đã thuộc một người tìm được
        x0, x1 = int(max(0, fx + fw / 2 - 3.5 * fw)), int(min(w, fx + fw / 2 + 3.5 * fw))
        y0, y1 = int(max(0, fy - 1.0 * fh)), int(min(h, fy + 10 * fh))
        crop = u8[y0:y1, x0:x1]
        if crop.size == 0:
            continue
        cs = min(1.0, max_side / max(crop.shape[:2]))
        if cs < 1:
            crop = cv2.resize(crop, (round(crop.shape[1] * cs), round(crop.shape[0] * cs)), interpolation=cv2.INTER_AREA)
        for pts, vis, m in _run_pose(crop)[:1]:
            people.append(_to_full(pts, vis, m, (x0, y0, x1, y1), w, h))
    people.sort(key=lambda p: -p.area())
    return people


def _segmenter():
    sg = getattr(_local, "seg", None)
    if sg is None:
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision as mp_vision
        opts = mp_vision.ImageSegmenterOptions(
            base_options=BaseOptions(model_asset_buffer=_find(SEG_FILE).read_bytes()),
            running_mode=mp_vision.RunningMode.IMAGE, output_confidence_masks=True, output_category_mask=False)
        sg = mp_vision.ImageSegmenter.create_from_options(opts)
        _local.seg = sg
    return sg


def segment(rgb: np.ndarray, max_side: int = 1024) -> dict[str, np.ndarray] | None:
    """Xác suất từng lớp (float32, độ phân giải ≤ max_side). None nếu thiếu mô hình."""
    if not seg_available():
        return None
    import mediapipe as mp
    h, w = rgb.shape[:2]
    s = min(1.0, max_side / max(h, w))
    u8 = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    if s < 1:
        u8 = cv2.resize(u8, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    res = _segmenter().segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(u8)))
    out = {}
    for name, idx in SEG_CLASSES.items():
        if idx < len(res.confidence_masks):
            m = res.confidence_masks[idx].numpy_view().astype(np.float32)
            out[name] = m[..., 0] if m.ndim == 3 else m
    return out


def straight_lines(rgb: np.ndarray, min_len: float) -> np.ndarray:
    """Đoạn thẳng dài (LSD) – cửa, cột, khung tranh… dễ bị cong khi biến dạng cơ thể. Trả về (N, 4) x0,y0,x1,y1."""
    g = cv2.cvtColor((np.clip(rgb, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    lsd = cv2.createLineSegmentDetector()
    lines = lsd.detect(g)[0]
    if lines is None:
        return np.zeros((0, 4), np.float32)
    lines = lines.reshape(-1, 4)
    ln = np.hypot(lines[:, 2] - lines[:, 0], lines[:, 3] - lines[:, 1])
    return lines[ln >= min_len]


def _thumb_key(rgb: np.ndarray):
    small = cv2.resize(cv2.cvtColor(np.ascontiguousarray(rgb, dtype=np.float32), cv2.COLOR_RGB2GRAY), (32, 32),
                       interpolation=cv2.INTER_AREA)
    return rgb.shape[:2], ((small * 12).astype(np.uint8)).tobytes()


def segment_cached(rgb: np.ndarray, ctx=None) -> dict[str, np.ndarray] | None:
    """segment() có cache trong phiên (các bước chỉ đổi màu dùng lại kết quả)."""
    if ctx is None:
        return segment(rgb)
    cache = ctx.shared.setdefault("segment", {})
    key = _thumb_key(rgb)
    if key not in cache:
        if len(cache) > 8:
            cache.clear()
        cache[key] = segment(rgb)
    return cache[key]
