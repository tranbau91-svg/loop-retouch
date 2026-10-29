"""Biến dạng (warp), dáng mặt, mắt/răng/môi – trên khuôn mặt tổng hợp có landmark đúng thứ tự MediaPipe."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from conftest import synthetic_face
from loop_style.edit import EditSession, default_ops
from loop_style.edit.ops.face_shape import FaceShapeOp
from loop_style.edit.ops.features import FeaturesOp
from loop_style.image_io import LoadedImage
from loop_style.vision import face as F
from loop_style.vision.warp import Field, Radial, Translate, apply_field, make_safe, min_jacobian


@pytest.fixture
def face_img(monkeypatch):
    img, face, spots = synthetic_face()
    monkeypatch.setattr(F, "detect", lambda rgb, **k: [face])
    monkeypatch.setattr(F, "available", lambda: True)
    return img, face


def _run(op, img, **kw):
    p = op.validate(kw)
    return op.apply(img, p, op.analyze(img, p, None))


# ------------------------------------------------------------------ warp
def test_empty_field_identity_and_outside_roi_untouched():
    img = np.random.default_rng(0).random((200, 300, 3)).astype(np.float32)
    assert np.array_equal(apply_field(img, Field()), img)
    f = Field([Translate((0.5, 0.3), (0.02, 0.0), 0.03)], roi=(0.3, 0.1, 0.7, 0.55))
    out = apply_field(img, f)
    assert np.array_equal(out[:, :80], img[:, :80]) and np.array_equal(out[130:], img[130:])
    assert not np.array_equal(out, img)


def test_translate_moves_content():
    img = np.zeros((200, 200, 3), np.float32)
    cv2.circle(img, (100, 100), 10, (1, 1, 1), -1)
    f = Field([Translate((0.5, 0.5), (0.05, 0.0), 0.08)], roi=(0, 0, 1, 1))
    out = apply_field(img, f)
    ys, xs = np.nonzero(out[..., 0] > 0.5)
    assert abs(xs.mean() - 110) < 2.0                      # chấm tròn dịch sang phải 0,05 × 200 = 10 px


def test_fold_protection():
    f = Field([Translate((0.5, 0.5), (0.2, 0.0), 0.02)], roi=(0, 0, 1, 1))   # dịch quá lớn so với bán kính -> gập
    assert min_jacobian(f, 400, 400) < 0.35
    make_safe(f, 400, 400)
    assert f.scale < 1 and min_jacobian(f, 400, 400) >= 0.35


def test_radial_enlarges():
    img = np.zeros((200, 200, 3), np.float32)
    cv2.circle(img, (100, 100), 15, (1, 1, 1), -1)
    out = apply_field(img, Field([Radial((0.5, 0.5), 0.2, 0.1)], roi=(0, 0, 1, 1)))
    assert (out[..., 0] > 0.5).sum() > 1.1 * (img[..., 0] > 0.5).sum()


# ------------------------------------------------------------------ dáng mặt
def test_face_shape_default_identity(face_img):
    assert FaceShapeOp().is_identity(FaceShapeOp().validate({}))


def test_slim_narrows_jaw_only_near_face(face_img):
    img, face = face_img
    out = _run(FaceShapeOp(), img, slim=100)
    h, w = img.shape[:2]
    pts = face.px(w, h)
    y = int(pts[F.JAW_R[3]][1])                             # hàng ngang qua góc hàm

    def width(x):
        row = cv2.cvtColor(x, cv2.COLOR_RGB2Lab)[y, :, 1]   # da có a* cao hơn nền xanh
        idx = np.nonzero(row > 5)[0]
        return idx.max() - idx.min()

    assert width(out) < width(img) - 4
    assert np.array_equal(out[:, :20], img[:, :20])         # mép ảnh xa khuôn mặt không đổi
    assert np.all(np.isfinite(out)) and out.min() >= 0 and out.max() <= 1


def test_face_shape_preview_matches_full(face_img):
    img, face = face_img
    op = FaceShapeOp()
    p = op.validate({"slim": 80, "eyes": 60})
    st = op.analyze(img, p, None)
    small = op.apply(img, p, st)
    big = cv2.resize(img, (img.shape[1] * 2, img.shape[0] * 2), interpolation=cv2.INTER_CUBIC)
    down = cv2.resize(op.apply(big, p, st), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)
    assert np.abs(down - small).mean() < 2 / 255


# ------------------------------------------------------------------ mắt / răng / môi
def _mean_lab(x, m):
    return cv2.cvtColor(x, cv2.COLOR_RGB2Lab)[m].mean(0)


def test_teeth_whiten_and_lips(face_img):
    img, face = face_img
    h, w = img.shape[:2]
    inner = cv2.erode(F.poly_mask((h, w), face.px(w, h), F.LIPS_INNER), np.ones((5, 5), np.uint8)) > 0.5
    out = _run(FeaturesOp(), img, teeth=100)
    assert _mean_lab(out, inner)[2] < _mean_lab(img, inner)[2] - 4        # bớt vàng
    lips = (F.poly_mask((h, w), face.px(w, h), F.LIPS_OUTER) > 0.5) & ~F.dilate(inner.astype(np.float32), 4).astype(bool)
    out2 = _run(FeaturesOp(), img, lips=100)
    c = lambda x: np.hypot(*_mean_lab(x, lips)[1:])  # noqa: E731
    assert c(out2) > c(img) * 1.2


def test_eye_white_brightens_sclera_only(face_img):
    img, face = face_img
    h, w = img.shape[:2]
    out = _run(FeaturesOp(), img, eye_white=100)
    skin = (cv2.erode(F.poly_mask((h, w), face.px(w, h), F.FACE_OVAL), np.ones((41, 41), np.uint8)) > 0.5) & \
        (F.dilate(F.poly_mask((h, w), face.px(w, h), F.RIGHT_EYE) + F.poly_mask((h, w), face.px(w, h), F.LEFT_EYE), 8) < 0.5)
    assert np.array_equal(out[skin], img[skin])             # da không bị đụng tới
    sclera = cv2.erode(F.poly_mask((h, w), face.px(w, h), F.RIGHT_EYE), np.ones((3, 3), np.uint8)) > 0.5
    assert out[sclera].max() <= 1.0 and np.abs(out - img).max() > 0


def test_pipeline_order_and_errors(face_img):
    img, face = face_img
    s = EditSession(LoadedImage(rgb=img, path="/x.jpg"), default_ops())
    keys = [o.key for o in s.ops]
    assert keys.index("face_shape") < keys.index("cleanup") < keys.index("skin") < keys.index("features")
    s.set("face_shape", {"slim": 50})
    s.set("skin", {"smooth": 50})
    s.set("features", {"teeth": 50})
    out = s.render_preview()
    assert not s.errors and out.shape == img.shape
    assert s.undo() and s.params["features"]["teeth"] == 0
