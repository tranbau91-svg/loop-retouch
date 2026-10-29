"""GĐ5: inpainting, cọ xoá vật thừa, tóc con, nếp nhăn vải; LaMa thật chạy khi có mô hình (LOOP_TEST_LAMA=1)."""
from __future__ import annotations

import os
import time
from pathlib import Path

import cv2
import numpy as np
import pytest

from conftest import scene
from loop_style.edit import EditSession, default_ops
from loop_style.edit.ops.base import OpError
from loop_style.edit.ops.cleanup import CleanupOp, HairOp, flyaway_mask, strokes_mask
from loop_style.edit.ops.fabric import FabricOp
from loop_style.image_io import LoadedImage
from loop_style.vision import body as B
from loop_style.vision import inpaint as I


def _blob_scene():
    img = scene(4, 600, 400)
    clean = img.copy()
    cv2.circle(img, (300, 150), 20, (0.9, 0.1, 0.1), -1)          # “vật thừa” đỏ trên nền
    return img, clean


def test_telea_fills_with_surroundings():
    img, clean = _blob_scene()
    m = np.zeros(img.shape[:2], np.float32)
    cv2.circle(m, (300, 150), 24, 1, -1)
    out = I.inpaint(img, m, "opencv")
    patch = (slice(140, 160), slice(290, 310))
    assert np.abs(out[patch].mean((0, 1)) - clean[patch].mean((0, 1))).max() < 0.08
    far = m == 0
    far = cv2.erode(far.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
    assert np.array_equal(out[far], img[far])


def test_cleanup_op_strokes_validation_and_identity():
    op = CleanupOp()
    assert op.is_identity(op.validate({}))
    p = op.validate({"strokes": [{"pts": [[0.5, 0.375], [0.5, 0.376]], "r": 0.05}, {"pts": [[2, -1]], "r": 9}]})
    assert p["strokes"][1]["pts"] == [[1.0, 0.0]] and p["strokes"][1]["r"] == 0.2      # kẹp vào biên hợp lệ
    with pytest.raises(OpError):
        op.validate({"strokes": [{"bad": 1}]})


def test_cleanup_removes_object_resolution_independent():
    img, clean = _blob_scene()
    op = CleanupOp()
    p = op.validate({"strokes": [{"pts": [[0.5, 0.375]], "r": 0.045}], "method": "opencv"})
    out = op.apply(img, p, None)
    red = lambda x: ((x[..., 0] > 0.7) & (x[..., 1] < 0.3)).sum()  # noqa: E731
    assert red(img) > 1000 and red(out) < 0.05 * red(img)
    big = cv2.resize(img, (1200, 800), interpolation=cv2.INTER_CUBIC)
    m_small, m_big = strokes_mask(p["strokes"], 600, 400), strokes_mask(p["strokes"], 1200, 800)
    assert abs(m_big.sum() / 4 - m_small.sum()) / m_small.sum() < 0.05                  # cùng vùng ở mọi độ phân giải
    out_big = op.apply(big, p, None)
    assert red(out_big) < 0.05 * red(big)


def test_cleanup_in_session_undo():
    img, _ = _blob_scene()
    s = EditSession(LoadedImage(rgb=img, path="/x.jpg"), default_ops())
    s.set("cleanup", {"strokes": [{"pts": [[0.5, 0.375]], "r": 0.045}], "method": "opencv"})
    out = s.render_preview()
    assert not s.errors and not np.array_equal(out, img)
    s.undo()
    assert np.array_equal(s.render_preview(), s.proxy)


def test_flyaway_hair_removed_on_background_only(monkeypatch):
    h, w = 400, 400
    img = np.full((h, w, 3), 0.85, np.float32)
    cv2.circle(img, (200, 230), 110, (0.1, 0.08, 0.07), -1)                 # khối tóc
    for (x0, y0), (x1, y1) in (((112, 160), (88, 128)), ((288, 160), (312, 128))):   # 2 sợi tóc bay sát đầu
        cv2.line(img, (x0, y0), (x1, y1), (0.12, 0.1, 0.09), 1, lineType=cv2.LINE_AA)
    hair = np.zeros((h, w), np.float32)
    cv2.circle(hair, (200, 230), 110, 1, -1)
    seg = {"hair": hair, "background": 1 - hair}
    m = flyaway_mask(img, seg, 1.0)
    assert m[125:150].sum() > 30                                            # tìm thấy sợi tóc
    assert m[200:260, 150:250].sum() == 0                                   # không đụng khối tóc chính
    out = HairOp().apply(img, HairOp().validate({"flyaway": 100}), seg)
    strand_px = (img[126:150, 80:320, 0] < 0.5) & ~(cv2.dilate(hair, np.ones((5, 5), np.uint8))[126:150, 80:320] > 0)
    left = (out[126:150, 80:320, 0] < 0.5) & ~(cv2.dilate(hair, np.ones((5, 5), np.uint8))[126:150, 80:320] > 0)
    assert strand_px.sum() > 20 and left.sum() < 0.3 * strand_px.sum()


def test_fabric_flattens_satin_keeps_lace():
    h, w = 500, 500
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wrinkles = 0.08 * np.sin(xx / 3.5)                                      # nếp nhăn mềm, bước sóng ~4% ảnh
    lace = 0.06 * ((np.sin(xx * 0.9) * np.sin(yy * 0.9)) > 0.3)             # hoa văn ren cùng thang nếp nhăn
    L = 0.8 + wrinkles
    L[:, 250:] += lace[:, 250:]                                             # nửa phải: vải ren
    img = np.repeat(np.clip(L, 0, 1)[..., None], 3, axis=2).astype(np.float32)
    seg = {"clothes": np.ones((h, w), np.float32), "background": np.zeros((h, w), np.float32)}
    out = FabricOp().apply(img, FabricOp().validate({"clothes": 100}), seg)

    def band(x, sl):
        g = x[..., 0]
        return (cv2.GaussianBlur(g, (0, 0), 2) - cv2.GaussianBlur(g, (0, 0), 15))[50:-50][:, sl].std()

    satin, lace_sl = slice(30, 200), slice(300, 450)
    assert band(out, satin) < 0.5 * band(img, satin)                        # satin: nếp nhăn giảm
    assert band(out, lace_sl) > 0.9 * band(img, lace_sl)                    # ren: hoa văn giữ nguyên


def test_hair_and_fabric_need_segmenter(monkeypatch):
    monkeypatch.setattr(B, "seg_available", lambda: False)
    img = scene(1, 200, 150)
    for op, kw in ((HairOp(), {"flyaway": 50}), (FabricOp(), {"clothes": 50})):
        with pytest.raises(OpError):
            op.analyze(img, op.validate(kw), None)


@pytest.mark.skipif(not os.environ.get("LOOP_TEST_LAMA"), reason="cần mô hình LaMa thật (LOOP_TEST_LAMA=1)")
def test_lama_real(monkeypatch):
    monkeypatch.setenv("LOOP_STYLE_MODELS", str(Path.home() / "Library/Application Support/LoopStyleLearning/models"))
    assert I.lama_available()
    img, clean = _blob_scene()
    m = np.zeros(img.shape[:2], np.float32)
    cv2.circle(m, (300, 150), 24, 1, -1)
    t = time.time()
    out = I.inpaint(img, m, "lama")
    assert time.time() - t < 30
    patch = (slice(140, 160), slice(290, 310))
    assert np.abs(out[patch].mean((0, 1)) - clean[patch].mean((0, 1))).max() < 0.08
    assert I._model["device"] in ("mps", "cpu")
