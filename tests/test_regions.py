"""Vùng da / lá / trời / trắng. Nhánh 'mô hình da học từ khuôn mặt' được kiểm bằng bbox mặt giả lập
(không có ảnh chân dung công khai trong bộ test) – phát hiện mặt thật bằng YuNet cần kiểm trên ảnh thật."""
from __future__ import annotations

import numpy as np

from conftest import scene
from loop_style import regions
from loop_style.analyzer import StyleAnalyzer


def test_masks_locate_regions():
    rgb = scene(3, 600, 400)
    m = regions.compute_masks(rgb, detect=False)
    h, w = rgb.shape[:2]
    assert m.green[3 * h // 4 + 10:].mean() > 0.7          # cỏ
    assert m.sky[: h // 4 - 10].mean() > 0.5                # trời
    assert m.white[h // 4 + 10: 3 * h // 4 - 10, w // 3 + 10: w // 2 - 10].mean() > 0.7   # váy trắng
    assert m.skin[h // 4 + 10: 3 * h // 4 - 10, w // 5 + 10: w // 3 - 10].mean() > 0.7   # da
    assert m.skin[3 * h // 4 + 10:].mean() < 0.05            # cỏ không bị nhận nhầm là da
    assert not m.skin_from_faces


def test_skin_model_from_detected_face(monkeypatch):
    rgb = scene(4, 600, 400)
    h, w = rgb.shape[:2]
    box = (w // 5 + 5, h // 4 + 5, w // 3 - w // 5 - 10, h // 2 - 10)
    monkeypatch.setattr(regions, "detect_faces", lambda *_a, **_k: ([box], "yunet"))
    m = regions.compute_masks(rgb)
    assert m.skin_from_faces and m.face_method == "yunet"
    assert m.skin[h // 4 + 10: 3 * h // 4 - 10, w // 5 + 10: w // 3 - 10].mean() > 0.7
    assert m.skin[h // 4 + 10: 3 * h // 4 - 10, w // 3 + 10: w // 2 - 10].mean() < 0.05   # váy không phải da
    f, _ = StyleAnalyzer().analyze_array(rgb)
    assert f["skin"]["reliable"] and f["skin"]["face_count"] == 1
    assert 25 < f["skin"]["hue"] < 75


def test_features_are_measured_not_constant():
    a, _ = StyleAnalyzer(detect_faces=False).analyze_array(scene(1, 400, 300, exposure=0.7))
    b, _ = StyleAnalyzer(detect_faces=False).analyze_array(scene(1, 400, 300, exposure=1.1))
    assert b["light"]["L_mean"] > a["light"]["L_mean"] + 5
    assert a["detail"]["noise_sigma"] > 0 and a["detail"]["sharpness"] > 0
    assert len(a["color"]["dominant"]) == 5
