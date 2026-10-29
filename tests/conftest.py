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
