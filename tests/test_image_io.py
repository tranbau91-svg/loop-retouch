"""Đọc/ghi ảnh: định dạng, orientation, 16-bit, ảnh lỗi, không ghi đè ảnh gốc."""
from __future__ import annotations

import cv2
import numpy as np
import pytest
from PIL import Image

from conftest import file_hash, save_rgb, scene
from loop_style.image_io import ImageLoadError, ImageSaveError, load_image, save_image


def test_load_jpeg_png_tiff(tmp_path):
    rgb = scene(1, 300, 200)
    for ext in ("jpg", "jpeg", "png", "tif", "tiff"):
        p = save_rgb(rgb, tmp_path / f"a.{ext}")
        li = load_image(p)
        assert li.rgb.shape == (200, 300, 3)
        assert li.rgb.dtype == np.float32 and 0 <= li.rgb.min() and li.rgb.max() <= 1
        assert li.bit_depth == 8


def test_exif_orientation_applied_and_preserved_on_export(tmp_path):
    rgb = scene(2, 300, 200)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    exif = im.getexif()
    exif[0x0112] = 6  # xoay 90° theo chiều kim đồng hồ khi hiển thị
    src = tmp_path / "rot.jpg"
    im.save(src, exif=exif.tobytes(), quality=95)
    li = load_image(src)
    assert li.rgb.shape[:2] == (300, 200)   # đã xoay đúng hướng hiển thị
    assert li.orientation == 6
    out = save_image(li.rgb, tmp_path / "out.jpg", source=li)
    o = Image.open(out)
    assert o.size == (200, 300)               # độ phân giải giữ nguyên
    assert o.getexif().get(0x0112, 1) == 1    # pixel đã xoay -> orientation đặt về 1, hiển thị đúng hướng


def test_16bit_tiff_roundtrip(tmp_path):
    a16 = (scene(3, 160, 120) * 65535).astype(np.uint16)
    src = tmp_path / "x16.tif"
    cv2.imwrite(str(src), cv2.cvtColor(a16, cv2.COLOR_RGB2BGR))
    li = load_image(src)
    assert li.bit_depth == 16 and li.rgb.shape == (120, 160, 3)
    assert np.abs(li.rgb - a16 / 65535.0).max() < 1e-4
    out = save_image(li.rgb, tmp_path / "o16.tif", source=li)
    back = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    assert back.dtype == np.uint16 and back.shape == (120, 160, 3)


def test_png_alpha_and_grayscale(tmp_path):
    rgba = np.zeros((50, 60, 4), np.uint8)
    rgba[..., :3] = 120
    rgba[..., 3] = 255
    Image.fromarray(rgba, "RGBA").save(tmp_path / "a.png")
    Image.fromarray(np.full((50, 60), 90, np.uint8), "L").save(tmp_path / "g.jpg")
    assert load_image(tmp_path / "a.png").rgb.shape == (50, 60, 3)
    assert load_image(tmp_path / "g.jpg").rgb.shape == (50, 60, 3)


def test_corrupt_and_missing_files(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"\xff\xd8\xff\xe0 not really a jpeg")
    with pytest.raises(ImageLoadError):
        load_image(bad)
    with pytest.raises(ImageLoadError):
        load_image(tmp_path / "khong_co.jpg")


def test_never_overwrite_source(tmp_path):
    src = save_rgb(scene(4, 100, 80), tmp_path / "src.jpg")
    h = file_hash(src)
    li = load_image(src)
    with pytest.raises(ImageSaveError):
        save_image(li.rgb, src, source=li, overwrite=True)
    other = save_rgb(scene(5, 100, 80), tmp_path / "other.jpg")
    with pytest.raises(ImageSaveError):
        save_image(li.rgb, other, source=li)          # file khác đã tồn tại -> cần overwrite=True
    assert file_hash(src) == h


def test_invalid_pixels_rejected(tmp_path):
    bad = np.full((10, 10, 3), np.nan, np.float32)
    with pytest.raises(ImageSaveError):
        save_image(bad, tmp_path / "nan.jpg")
