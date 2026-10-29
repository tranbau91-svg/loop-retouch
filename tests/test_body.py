"""Dáng cơ thể & kéo chân trên người tổng hợp (khớp + mặt nạ tiêm trực tiếp – không cần ảnh thật).
Ảnh thật: đặt LOOP_TEST_BODY=đường_dẫn ảnh toàn thân."""
from __future__ import annotations

import os

import cv2
import numpy as np
import pytest

from loop_style.edit import EditSession, default_ops
from loop_style.edit.ops import body as body_mod
from loop_style.edit.ops.base import OpError
from loop_style.edit.ops.body import BodyOp, LegsOp
from loop_style.image_io import LoadedImage
from loop_style.vision import body as B
from loop_style.vision.warp import min_jacobian


def synthetic_person(w=600, h=900, cx=300, floor=True, lines=False, neighbour=False):
    img = np.zeros((h, w, 3), np.float32) + np.array([0.75, 0.78, 0.8], np.float32)
    if lines:
        for x in range(40, w, 60):
            cv2.line(img, (x, 0), (x, h), (0.3, 0.3, 0.35), 3)
    m = np.zeros((h, w), np.uint8)
    sh_y, hip_y, knee_y, ank_y = 220, 470, 640, 800
    torso = np.array([[cx - 70, sh_y], [cx + 70, sh_y], [cx + 42, 400], [cx + 62, hip_y], [cx - 62, hip_y],
                      [cx - 42, 400]], np.int32)
    cv2.fillPoly(m, [torso], 1)
    cv2.circle(m, (cx, 150), 45, 1, -1)
    cv2.rectangle(m, (cx - 12, 185), (cx + 12, sh_y + 5), 1, -1)
    for sgn in (-1, 1):
        cv2.rectangle(m, (cx + sgn * 30 - 22, hip_y - 5), (cx + sgn * 30 + 22, ank_y), 1, -1)
        cv2.rectangle(m, (cx + sgn * 30 - 22, ank_y), (cx + sgn * 30 + 30 * sgn, ank_y + 30), 1, -1)
    img[m > 0] = np.array([0.8, 0.2, 0.25], np.float32)                      # áo dài đỏ
    if neighbour:
        cv2.rectangle(img, (cx + 85, 230), (cx + 160, 800), (0.2, 0.3, 0.7), -1)
    pts = np.zeros((33, 2), np.float32)
    pts[B.NOSE] = [cx, 150]
    pts[B.L_SH], pts[B.R_SH] = [cx + 65, sh_y], [cx - 65, sh_y]
    pts[B.L_HIP], pts[B.R_HIP] = [cx + 40, hip_y], [cx - 40, hip_y]
    pts[B.L_KNEE], pts[B.R_KNEE] = [cx + 30, knee_y], [cx - 30, knee_y]
    pts[B.L_ANK], pts[B.R_ANK] = [cx + 30, ank_y], [cx - 30, ank_y]
    for i, x in zip(B.FEET, (cx + 30, cx - 30, cx + 55, cx - 55)):
        pts[i] = [x, ank_y + 28]
    vis = np.ones(33, np.float32)
    person = B.Person(pts / np.array([w, h], np.float32), vis, m.astype(np.float32))
    people = [person]
    if neighbour:
        nm = np.zeros((h, w), np.float32)
        nm[230:800, cx + 85:cx + 160] = 1
        npts = pts.copy()
        npts[:, 0] += 120
        people.append(B.Person(npts / np.array([w, h], np.float32), vis, nm * 0 + nm))
        people[1].mask = nm
    if not floor:
        img = img[: ank_y + 10]
        for p_ in people:
            p_.pts = p_.pts * np.array([1, h / (ank_y + 10)], np.float32)
            p_.mask = p_.mask[: ank_y + 10]
        people[0].vis[[B.L_ANK, B.R_ANK] + B.FEET] = 0.1
    return np.clip(img, 0, 1), people


@pytest.fixture
def inject(monkeypatch):
    def _set(people):
        monkeypatch.setattr(body_mod, "people_cached", lambda rgb, ctx: people)
        monkeypatch.setattr(B, "pose_available", lambda: True)
    return _set


def _width(img, y):
    row = (img[y, :, 0] > 0.6) & (img[y, :, 1] < 0.45)        # chỉ màu áo đỏ (nền có thể có cột xám)
    idx = np.nonzero(row)[0]
    return idx.max() - idx.min() if len(idx) else 0


def run(op, img, **kw):
    p = op.validate(kw)
    st = op.analyze(img, p, None)
    return op.apply(img, p, st), st


def test_waist_slimming(inject):
    img, people = synthetic_person()
    inject(people)
    out, st = run(BodyOp(), img, waist=100)
    y = int(220 + 0.72 * 250)
    assert _width(out, y) < _width(img, y) - 6                 # eo nhỏ lại
    assert abs(_width(out, 150) - _width(img, 150)) <= 1       # đầu không đổi
    assert np.array_equal(out[:100], img[:100])                # phần trên đầu không đổi tuyệt đối
    assert np.array_equal(out[700:], img[700:])                # chân không bị chỉnh thân
    for f in st["fields"]:
        assert min_jacobian(f, img.shape[1], img.shape[0]) >= 0.35


def test_body_protections(inject):
    img, people = synthetic_person(lines=True, neighbour=True)
    inject(people)
    _, st = run(BodyOp(), img, waist=100)
    text = " ".join(st["notes"])
    assert "người khác" in text and "đường thẳng" in text


def test_legs_lengthen_keeps_size_and_upper_body(inject):
    img, people = synthetic_person()
    inject(people)
    out, st = run(LegsOp(), img, legs=100)
    assert out.shape == img.shape
    y0 = int(470 - 0.06 * 330) - 2
    assert np.array_equal(out[:y0], img[:y0])                  # thân trên giữ nguyên tuyệt đối
    col = out[:, 270, 1] < 0.5                                 # chân trái theo cột
    bottom_in = np.nonzero(img[:, 270, 1] < 0.5)[0].max()
    bottom_out = np.nonzero(col)[0].max()
    assert bottom_out - bottom_in >= 0.06 * 330                # chân dài thêm ≥ 6% (tối đa 8%)
    assert np.all(np.isfinite(out))


def test_legs_refuses_when_feet_hidden(inject):
    img, people = synthetic_person(floor=False)
    inject(people)
    with pytest.raises(OpError):
        run(LegsOp(), img, legs=100)
    out, st = run(LegsOp(), img, legs=100, allow_crop=True)
    assert any("ngoài khung" in n for n in st["notes"]) and out.shape == img.shape


def test_body_defaults_identity_and_session(inject):
    img, people = synthetic_person()
    inject(people)
    s = EditSession(LoadedImage(rgb=img, path="/x.jpg"), default_ops())
    assert [o.key for o in s.ops][:2] == ["body", "legs"]
    assert np.array_equal(s.render_preview(), s.proxy)
    s.set("body", {"waist": 60})
    s.set("legs", {"legs": 50})
    out = s.render_preview()
    assert not s.errors and not np.array_equal(out, s.proxy)
    full = s.render_full()
    assert full.shape == img.shape


@pytest.mark.skipif(not os.environ.get("LOOP_TEST_BODY"), reason="cần ảnh toàn thân thật (LOOP_TEST_BODY)")
def test_real_full_body(monkeypatch):
    from pathlib import Path
    from loop_style.image_io import load_image, resize_max
    # thư mục dữ liệu trong test được cô lập -> trỏ tới thư mục mô hình thật
    monkeypatch.setenv("LOOP_STYLE_MODELS", str(Path.home() / "Library/Application Support/LoopStyleLearning/models"))
    rgb = resize_max(load_image(os.environ["LOOP_TEST_BODY"]).rgb, 1800)
    people = B.detect_people(rgb)
    assert people
    out, _ = run(BodyOp(), rgb, waist=50)
    assert out.shape == rgb.shape


def test_background_repair_keeps_lines_straight(inject, monkeypatch):
    from loop_style.vision import inpaint as I
    img, people = synthetic_person(lines=True)
    inject(people)
    monkeypatch.setattr(body_mod, "lama_available", lambda: True)
    # LaMa thật cần mô hình 196 MB; trong test thay bằng Telea – kiểm tra phần ghép người/nền, không kiểm tra LaMa
    monkeypatch.setattr(body_mod, "inpaint", lambda im, m, meth="auto": I.inpaint(im, m, "opencv"))
    op = BodyOp()
    p_on = op.validate({"waist": 100, "protect_lines": False, "repair_bg": True})
    p_off = op.validate({"waist": 100, "protect_lines": False, "repair_bg": False})
    st = op.analyze(img, p_on, None)
    on, off = op.apply(img, p_on, st), op.apply(img, p_off, st)
    m = cv2.dilate(people[0].mask, np.ones((25, 25), np.uint8)) < 0.5      # nền cách người > 12 px
    y = int(220 + 0.72 * 250)
    assert np.abs(on[y][m[y]] - img[y][m[y]]).max() < 1e-4                  # nền giữ nguyên -> đường thẳng không cong
    assert np.abs(off[y][m[y]] - img[y][m[y]]).max() > 0.01                 # co giãn nền thì cột bị dịch
    assert _width(on, y) < _width(img, y) - 6                               # eo vẫn thon
