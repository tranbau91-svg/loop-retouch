"""Fixture chung: thư mục dữ liệu tạm (không đụng hồ sơ thật) và bộ sinh ảnh tổng hợp có kiểm soát."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("LOOP_STYLE_HOME", str(home))
    return home


@pytest.fixture
def lib(isolated_home):
    from loop_style.library import StyleLibrary
    return StyleLibrary(workers=2)


def scene(seed: int, w: int = 720, h: int = 480, exposure: float = 1.0, cast=(0.0, 0.0, 0.0),
          green: bool = True) -> np.ndarray:
    """Cảnh tổng hợp: trời, cỏ, mảng màu da, váy trắng, vùng tối, gradient nền + nhiễu nhẹ."""
    r = np.random.default_rng(seed)
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    img = np.zeros((h, w, 3), np.float32) + (0.2 + 0.5 * x)
    img[: h // 4] = [0.55, 0.70, 0.92]                       # trời
    if green:
        img[3 * h // 4:] = [0.22, 0.48, 0.18]                # cỏ
    img[h // 4: 3 * h // 4, w // 5: w // 3] = [0.86, 0.66, 0.55]   # da
    img[h // 4: 3 * h // 4, w // 3: w // 2] = [0.90, 0.90, 0.89]   # váy trắng
    img[h // 4: 3 * h // 4, 3 * w // 4:] = [0.06, 0.06, 0.07]      # vest đen
    img = img * exposure + np.asarray(cast, np.float32)
    img += r.normal(0, 0.015, img.shape).astype(np.float32)
    return np.clip(img, 0, 1)


def grade(rgb: np.ndarray, dL=0.0, da=0.0, db=0.0, Lscale=1.0) -> np.ndarray:
    """Áp một 'phong cách' đã biết trong Lab để làm ảnh mẫu."""
    lab = cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2Lab)
    lab[..., 0] = np.clip(lab[..., 0] * Lscale + dL, 0, 100)
    lab[..., 1] += da
    lab[..., 2] += db
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_Lab2RGB), 0, 1)


def save_rgb(rgb: np.ndarray, path: Path, **kw) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, **kw)
    return path


def lab_mean(rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2Lab).reshape(-1, 3).mean(0)


@pytest.fixture
def warm_refs(tmp_path):
    """8 ảnh mẫu tông ấm, sáng nhẹ (phong cách 'Loop Film Warm')."""
    return [save_rgb(grade(scene(i, exposure=0.9 + 0.03 * i), dL=4, da=2, db=12), tmp_path / "warm" / f"w{i}.jpg",
                     quality=95) for i in range(8)]


@pytest.fixture
def cool_refs(tmp_path):
    return [save_rgb(grade(scene(100 + i), dL=-2, da=-1, db=-10), tmp_path / "cool" / f"c{i}.jpg", quality=95)
            for i in range(8)]


@pytest.fixture
def new_image(tmp_path):
    return save_rgb(scene(999), tmp_path / "input" / "new.jpg", quality=95)


def file_hash(p: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@pytest.fixture
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


def synthetic_face(w: int = 640, h: int = 640, seed: int = 0, blemishes: int = 12):
    """Khuôn mặt tổng hợp + landmark 478 điểm đặt đúng thứ tự chỉ số MediaPipe cho các đường viền dùng trong code
    (oval, mắt, lông mày, môi, mống mắt, má, trán, cằm, hàm). Trả về (rgb, Face, toạ độ các đốm mụn)."""
    from loop_style.vision import face as F
    r = np.random.default_rng(seed)
    img = np.zeros((h, w, 3), np.float32) + np.array([0.18, 0.32, 0.22], np.float32)   # nền xanh
    cx, cy, rx, ry = w * 0.5, h * 0.52, w * 0.27, h * 0.36
    pts = np.tile(np.array([cx, cy], np.float32), (F.N_LANDMARKS, 1))

    def ring(idx, ccx, ccy, ax, ay, start=-np.pi / 2):
        t = start + np.linspace(0, 2 * np.pi, len(idx), endpoint=False)
        for i, tt in zip(idx, t):
            pts[i] = [ccx + ax * np.cos(tt), ccy + ay * np.sin(tt)]

    ring(F.FACE_OVAL, cx, cy, rx, ry)
    ex, ey, ew, eh = rx * 0.45, cy - ry * 0.18, rx * 0.26, ry * 0.07
    ring(F.RIGHT_EYE, cx - ex, ey, ew, eh, start=np.pi)
    ring(F.LEFT_EYE, cx + ex, ey, ew, eh, start=0)
    ring(F.RIGHT_BROW, cx - ex, ey - ry * 0.2, ew * 1.1, eh * 0.6)
    ring(F.LEFT_BROW, cx + ex, ey - ry * 0.2, ew * 1.1, eh * 0.6)
    my = cy + ry * 0.5
    ring(F.LIPS_OUTER, cx, my, rx * 0.35, ry * 0.09, start=np.pi)
    ring(F.LIPS_INNER, cx, my, rx * 0.28, ry * 0.035, start=np.pi)
    ring(F.RIGHT_IRIS, cx - ex, ey, eh * 0.9, eh * 0.9)
    ring(F.LEFT_IRIS, cx + ex, ey, eh * 0.9, eh * 0.9)
    pts[F.RIGHT_IRIS_C] = [cx - ex, ey]
    pts[F.LEFT_IRIS_C] = [cx + ex, ey]
    pts[F.CHEEK_R] = [cx - rx * 0.55, cy + ry * 0.15]
    pts[F.CHEEK_L] = [cx + rx * 0.55, cy + ry * 0.15]
    pts[F.FOREHEAD] = [cx, cy - ry * 0.6]
    pts[F.NOSE_TIP] = [cx, cy + ry * 0.15]
    pts[F.NOSE_WING_R] = [cx - rx * 0.15, cy + ry * 0.2]
    pts[F.NOSE_WING_L] = [cx + rx * 0.15, cy + ry * 0.2]
    # các điểm oval có chỉ số trùng với hàm/cằm/hai bên giữ nguyên vị trí trên oval
    yy, xx = np.mgrid[0:h, 0:w]
    face = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    skin = np.array([0.86, 0.68, 0.58], np.float32)
    blotch = (cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 14) * 0.6
              + cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 4) * 0.5)
    pores = r.normal(0, 0.012, (h, w)).astype(np.float32)
    for c in range(3):
        img[..., c] = np.where(face, skin[c] + blotch * 0.04 + pores, img[..., c])
    spots = []
    for _ in range(blemishes):
        sx, sy = cx + r.uniform(-0.45, 0.45) * rx, cy + r.uniform(0.0, 0.35) * ry
        cv2.circle(img, (int(sx), int(sy)), 3, (0.62, 0.36, 0.32), -1, lineType=cv2.LINE_AA)
        spots.append((int(sx), int(sy)))
    for e in (F.RIGHT_EYE, F.LEFT_EYE):
        cv2.fillPoly(img, [pts[e].round().astype(np.int32)], (0.95, 0.95, 0.95), lineType=cv2.LINE_AA)
    for c_ in (F.RIGHT_IRIS_C, F.LEFT_IRIS_C):
        cv2.circle(img, tuple(int(v) for v in pts[c_]), int(eh * 0.9), (0.25, 0.15, 0.1), -1)
    for b_ in (F.RIGHT_BROW, F.LEFT_BROW):
        cv2.fillPoly(img, [pts[b_].round().astype(np.int32)], (0.2, 0.15, 0.12), lineType=cv2.LINE_AA)
    cv2.fillPoly(img, [pts[F.LIPS_OUTER].round().astype(np.int32)], (0.75, 0.25, 0.3), lineType=cv2.LINE_AA)
    cv2.fillPoly(img, [pts[F.LIPS_INNER].round().astype(np.int32)], (0.9, 0.86, 0.72), lineType=cv2.LINE_AA)
    img = np.clip(img, 0, 1)
    return img, F.Face(pts / np.array([w, h], np.float32)), spots
