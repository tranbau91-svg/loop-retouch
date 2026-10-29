"""Retouch da: giữ nguyên mắt/môi/lông mày/nền, xoá đốm, làm mịn giữ texture, giới hạn sáng da, preview≈export.
Landmark được tiêm từ khuôn mặt tổng hợp (không cần ảnh chân dung). Ảnh thật: đặt LOOP_TEST_FACE=đường_dẫn."""
from __future__ import annotations

import os

import cv2
import numpy as np
import pytest

from conftest import synthetic_face
from loop_style.edit import EditSession, default_ops
from loop_style.edit.ops.skin import SkinOp
from loop_style.image_io import LoadedImage
from loop_style.vision import face as F

OP = SkinOp()


@pytest.fixture
def face_img(monkeypatch):
    img, face, spots = synthetic_face()
    monkeypatch.setattr(F, "detect", lambda rgb, **k: [face])
    monkeypatch.setattr(F, "available", lambda: True)
    return img, face, spots


def _L(x):
    return cv2.cvtColor(x.astype(np.float32), cv2.COLOR_RGB2Lab)[..., 0]


def _region(img, face, idx, erode=3):
    h, w = img.shape[:2]
    m = F.poly_mask((h, w), face.px(w, h), idx)
    return cv2.erode(m, np.ones((erode * 2 + 1,) * 2, np.uint8)) > 0.5


def run(img, face, **kw):
    p = OP.validate(kw)
    return OP.apply(img, p, OP.analyze(img, p, None))


def test_defaults_identity(face_img):
    assert OP.is_identity(OP.validate({}))


def test_features_and_background_untouched(face_img):
    img, face, _ = face_img
    out = run(img, face, smooth=100, texture=-100, blemish=100, even_tone=100, dark_circles=100, shine=100,
              brightness=50)
    h, w = img.shape[:2]
    for idx in (F.RIGHT_EYE, F.LEFT_EYE, F.RIGHT_BROW, F.LEFT_BROW, F.LIPS_OUTER):
        m = _region(img, face, idx)
        assert np.abs(out[m] - img[m]).max() < 2 / 255, idx[:3]
    far = F.dilate(F.poly_mask((h, w), face.px(w, h), F.FACE_OVAL), 0.3 * face.width_px(w, h)) < 0.5
    assert np.array_equal(out[far], img[far])


def test_blemishes_removed(face_img):
    img, face, spots = face_img
    out = run(img, face, blemish=100)
    L0, L1 = _L(img), _L(out)

    def contrast(L, x, y):
        ring = L[y - 9:y + 10, x - 9:x + 10]
        return float(np.median(ring) - L[y - 1:y + 2, x - 1:x + 2].mean())

    before = np.mean([contrast(L0, x, y) for x, y in spots])
    after = np.mean([contrast(L1, x, y) for x, y in spots])
    assert before > 8 and after < 0.35 * before


def test_smoothing_keeps_texture(face_img):
    img, face, _ = face_img
    out = run(img, face, smooth=100)
    h, w = img.shape[:2]
    from loop_style.edit.ops.skin import feature_mask
    cheek = _region(img, face, F.FACE_OVAL, erode=30) & (feature_mask((h, w), face.px(w, h), face.width_px(w, h), 3) < 0.5)
    L0, L1 = _L(img), _L(out)

    def bands(L):
        fine = L - cv2.GaussianBlur(L, (0, 0), 1.5)
        # dải "loang lổ / nếp nhỏ": ~0,7–2,5% bề rộng mặt (2.5–8 px với mặt 340 px); lỗ chân lông nhỏ hơn
        mid = cv2.GaussianBlur(L, (0, 0), 2.5) - cv2.GaussianBlur(L, (0, 0), 8)
        return fine[cheek].std(), mid[cheek].std()

    f0, m0 = bands(L0)
    f1, m1 = bands(L1)
    assert m1 < 0.6 * m0                                   # loang lổ giảm
    assert f1 > 0.8 * f0                                   # lỗ chân lông còn
    out2 = run(img, face, texture=-100)
    assert bands(_L(out2))[0] < 0.4 * f0                   # texture -100: chi tiết mịn giảm ≥ 60%


def test_brightness_is_capped(face_img):
    img, face, _ = face_img
    out = run(img, face, brightness=50)
    cheek = _region(img, face, F.FACE_OVAL, erode=40)
    d = (_L(out) - _L(img))[cheek]
    assert 3 < d.mean() <= 6.5


def test_preview_matches_full_resolution(face_img):
    img, face, _ = face_img
    big = cv2.resize(img, (img.shape[1] * 2, img.shape[0] * 2), interpolation=cv2.INTER_CUBIC)
    p = OP.validate({"smooth": 80, "blemish": 80, "even_tone": 60, "brightness": 20})
    small_out = OP.apply(img, p, [face])
    big_out = OP.apply(big, p, [face])                      # cùng state (toạ độ chuẩn hoá)
    down = cv2.resize(big_out, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)
    assert np.abs(down - small_out).mean() < 1.5 / 255


def test_no_face_reported(monkeypatch):
    monkeypatch.setattr(F, "detect", lambda rgb, **k: [])
    monkeypatch.setattr(F, "available", lambda: True)
    s = EditSession(LoadedImage(rgb=np.full((200, 300, 3), 0.5, np.float32), path="/x.jpg"), default_ops())
    s.set("skin", {"smooth": 50})
    out = s.render_preview()
    assert "skin" in s.errors and np.array_equal(out, s.proxy)


@pytest.mark.skipif(not os.environ.get("LOOP_TEST_FACE"), reason="cần ảnh chân dung thật (LOOP_TEST_FACE)")
def test_real_portrait():
    from loop_style.image_io import load_image, resize_max
    rgb = resize_max(load_image(os.environ["LOOP_TEST_FACE"]).rgb, 1800)
    faces = F.detect(rgb)
    assert faces
    out = OP.apply(rgb, OP.validate({"smooth": 60, "blemish": 60}), faces)
    assert out.shape == rgb.shape and np.all(np.isfinite(out))


def test_body_skin_only_inside_segment(monkeypatch):
    from loop_style.vision import body as B
    rng = np.random.default_rng(3)
    img = np.clip(np.array([0.85, 0.66, 0.56], np.float32) + rng.normal(0, 0.03, (300, 400, 3)).astype(np.float32), 0, 1)
    seg = np.zeros((300, 400), np.float32)
    seg[:, :200] = 1.0                                     # nửa trái là "da người", nửa phải là quần áo/nền
    monkeypatch.setattr(B, "seg_available", lambda: True)
    monkeypatch.setattr(B, "segment", lambda rgb, **k: {"body_skin": seg, "clothes": 1 - seg})
    op = SkinOp()
    p = op.validate({"body": 100})
    out = op.apply(img, p, op.analyze(img, p, None))
    assert np.array_equal(out[:, 230:], img[:, 230:])      # ngoài vùng da giữ nguyên tuyệt đối
    mid = lambda x: (cv2.GaussianBlur(_L(x), (0, 0), 2) - cv2.GaussianBlur(_L(x), (0, 0), 12))[20:280, 20:170].std()  # noqa: E731
    assert mid(out) < 0.7 * mid(img)
