"""Ánh sáng & màu và LUT: từng tham số đúng chiều, đơn điệu, an toàn, LUT identity."""
from __future__ import annotations

import cv2
import numpy as np
import pytest

from conftest import scene
from loop_style.edit.ops.base import OpError
from loop_style.edit.ops.light_color import LightColorOp
from loop_style.edit.ops.lut import LutOp, apply_lut, identity_cube, load_cube, write_cube

OP = LightColorOp()
IMG = scene(7, 600, 400)


def run(**kw):
    p = OP.validate(kw)
    return OP.apply(IMG, p, None)


def lab(x):
    return cv2.cvtColor(x.astype(np.float32), cv2.COLOR_RGB2Lab)


def test_defaults_identity_flag():
    assert OP.is_identity(OP.validate({}))
    assert not OP.is_identity(OP.validate({"exposure": 0.1}))


@pytest.mark.parametrize("name", ["exposure", "contrast", "highlights", "shadows", "whites", "blacks", "temperature",
                                  "tint", "vibrance", "saturation", "hsl_green_s", "hsl_red_h", "hsl_blue_l"])
def test_every_param_valid_output(name):
    for v in (OP.PARAMS[[p.name for p in OP.PARAMS].index(name)].lo, OP.PARAMS[[p.name for p in OP.PARAMS].index(name)].hi):
        out = run(**{name: v})
        assert out.shape == IMG.shape and np.all(np.isfinite(out)) and out.min() >= 0 and out.max() <= 1


def test_exposure_monotonic_and_no_hard_clip():
    means = [lab(run(exposure=e))[..., 0].mean() for e in (-1, -0.5, 0, 0.5, 1)]
    assert all(a < b for a, b in zip(means, means[1:]))
    # vùng váy trắng (0.9) khi +1 EV vẫn còn phân biệt được với trắng tinh (vai mềm, không cắt cứng)
    out = run(exposure=1.0)
    assert (out.max(axis=2) >= 0.999).mean() < 0.2


def test_contrast_expands_and_reduces():
    s0 = lab(IMG)[..., 0].std()
    assert lab(run(contrast=60))[..., 0].std() > s0 + 1
    assert lab(run(contrast=-60))[..., 0].std() < s0 - 1


def test_shadows_lift_dark_regions_only():
    h, w = IMG.shape[:2]
    out = run(shadows=80)
    dark_in = lab(IMG[h // 4 + 10:3 * h // 4 - 10, 3 * w // 4 + 10:])[..., 0].mean()
    dark_out = lab(out[h // 4 + 10:3 * h // 4 - 10, 3 * w // 4 + 10:])[..., 0].mean()
    sky_in = lab(IMG[:h // 4 - 10])[..., 0].mean()
    sky_out = lab(out[:h // 4 - 10])[..., 0].mean()
    assert dark_out > dark_in + 5
    assert abs(sky_out - sky_in) < 2


def test_highlights_recover_bright_regions():
    h, w = IMG.shape[:2]
    out = run(highlights=-80)
    dress = (slice(h // 4 + 10, 3 * h // 4 - 10), slice(w // 3 + 10, w // 2 - 10))
    assert lab(out[dress])[..., 0].mean() < lab(IMG[dress])[..., 0].mean() - 2


def test_temperature_and_tint_direction():
    assert lab(run(temperature=50))[..., 2].mean() > lab(IMG)[..., 2].mean() + 2
    assert lab(run(temperature=-50))[..., 2].mean() < lab(IMG)[..., 2].mean() - 2
    assert lab(run(tint=50))[..., 1].mean() > lab(IMG)[..., 1].mean() + 1


def test_saturation_and_hsl_band_targeting():
    c = lambda x: np.hypot(lab(x)[..., 1], lab(x)[..., 2]).mean()  # noqa: E731
    assert c(run(saturation=-100)) < 1.0
    h = IMG.shape[0]
    grass = slice(3 * h // 4 + 5, h)
    sky = slice(0, h // 4 - 5)
    out = run(hsl_green_s=-100)
    assert c(out[grass]) < 0.5 * c(IMG[grass])
    assert abs(c(out[sky]) - c(IMG[sky])) < 1.5       # dải lam không bị ảnh hưởng


def test_lut_identity_and_strength(tmp_path):
    path = tmp_path / "id.cube"
    write_cube(str(path), identity_cube(17))
    lut, dmin, dmax = load_cube(str(path))
    assert np.abs(apply_lut(IMG, lut, dmin, dmax) - IMG).max() < 1.5 / 255
    inv = identity_cube(17)[..., ::-1].copy()          # đảo kênh R<->B
    write_cube(str(tmp_path / "swap.cube"), inv)
    op = LutOp()
    p = op.validate({"path": str(tmp_path / "swap.cube"), "strength": 100})
    out = op.apply(IMG, p, op.analyze(IMG, p, None))
    assert np.abs(out[..., 0] - IMG[..., 2]).max() < 1.5 / 255
    p50 = op.validate({"path": str(tmp_path / "swap.cube"), "strength": 50})
    half = op.apply(IMG, p50, op.analyze(IMG, p50, None))
    assert np.abs(half - (IMG + out) / 2).max() < 1e-4


def test_lut_errors(tmp_path):
    bad = tmp_path / "bad.cube"
    bad.write_text("LUT_3D_SIZE 4\n0 0 0\n")
    with pytest.raises(OpError):
        load_cube(str(bad))
    one = tmp_path / "one.cube"
    one.write_text("LUT_1D_SIZE 2\n0 0 0\n1 1 1\n")
    with pytest.raises(OpError):
        load_cube(str(one))
    with pytest.raises(OpError):
        load_cube(str(tmp_path / "missing.cube"))
