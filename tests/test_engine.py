"""StyleTransferEngine: học thật sự thay đổi ảnh theo hướng ảnh mẫu, cường độ 0/100%, an toàn vùng trắng/tối/da,
giữ độ phân giải & orientation, không ghi đè ảnh gốc, nhất quán trong một bộ ảnh."""
from __future__ import annotations

import cv2
import numpy as np
import pytest
from PIL import Image

from conftest import file_hash, grade, lab_mean, save_rgb, scene
from loop_style.engine import StyleTransferEngine, tone_lut, unique_output_path
from loop_style.image_io import ImageSaveError, load_image, save_image
from loop_style.profile import GROUPS


@pytest.fixture
def warm_profile(lib, warm_refs):
    p = lib.create_profile("Loop Film Warm")
    lib.add_samples(p.id, warm_refs)
    return lib.analyze_profile(p.id)


@pytest.fixture
def cool_profile(lib, cool_refs):
    p = lib.create_profile("Cool")
    lib.add_samples(p.id, cool_refs)
    return lib.analyze_profile(p.id)


def test_strength_zero_is_identity(warm_profile, new_image):
    li = load_image(new_image)
    out, plan, _ = StyleTransferEngine().apply(li, warm_profile, strength=0.0)
    assert np.array_equal(out, li.rgb)


def test_all_groups_off_is_identity(warm_profile, new_image):
    li = load_image(new_image)
    out, _, _ = StyleTransferEngine().apply(li, warm_profile, 1.0, groups={k: False for k in GROUPS})
    assert np.array_equal(out, li.rgb)


def test_strength_full_valid_pixels(warm_profile, new_image):
    li = load_image(new_image)
    out, plan, _ = StyleTransferEngine().apply(li, warm_profile, strength=1.0)
    assert out.shape == li.rgb.shape and out.dtype == np.float32
    assert np.all(np.isfinite(out)) and out.min() >= 0.0 and out.max() <= 1.0
    assert not np.array_equal(out, li.rgb)


def test_learned_style_moves_toward_references(warm_profile, cool_profile, new_image):
    """Bằng chứng 'học thật': cùng một ảnh, hồ sơ ấm làm ấm lên, hồ sơ lạnh làm lạnh đi, theo đúng hướng ảnh mẫu."""
    li = load_image(new_image)
    eng = StyleTransferEngine()
    b_in = lab_mean(li.rgb)[2]
    warm_out, _, _ = eng.apply(li, warm_profile, 1.0)
    cool_out, _, _ = eng.apply(li, cool_profile, 1.0)
    b_warm_ref = warm_profile.aggregate["color.lab_mean"]["median"][2]
    b_cool_ref = cool_profile.aggregate["color.lab_mean"]["median"][2]
    assert lab_mean(warm_out)[2] > b_in + 3
    assert lab_mean(cool_out)[2] < b_in - 3
    # tiến lại gần mục tiêu
    assert abs(lab_mean(warm_out)[2] - b_warm_ref) < abs(b_in - b_warm_ref)
    assert abs(lab_mean(cool_out)[2] - b_cool_ref) < abs(b_in - b_cool_ref)


def test_strength_is_monotonic(warm_profile, new_image):
    li = load_image(new_image)
    eng = StyleTransferEngine()
    prep = eng.prepare(li)
    plan = eng.plan(prep, warm_profile)
    bs = [lab_mean(eng.render(li.rgb, plan, prep, s))[2] for s in (0, 0.25, 0.5, 0.75, 1.0)]
    assert all(b1 < b2 for b1, b2 in zip(bs, bs[1:]))


def test_tone_learns_brightness(lib, tmp_path, new_image):
    dark = [save_rgb(grade(scene(i), dL=-12, Lscale=0.95), tmp_path / "d" / f"d{i}.jpg", quality=95) for i in range(6)]
    p = lib.create_profile("Moody")
    lib.add_samples(p.id, dark)
    prof = lib.analyze_profile(p.id)
    li = load_image(new_image)
    out, plan, _ = StyleTransferEngine().apply(li, prof, 1.0)
    assert lab_mean(out)[0] < lab_mean(li.rgb)[0] - 3


def test_white_dress_and_shadows_protected(lib, tmp_path):
    bright = [save_rgb(grade(scene(i), dL=14, db=10), tmp_path / "b" / f"b{i}.jpg", quality=95) for i in range(6)]
    p = lib.create_profile("Bright")
    lib.add_samples(p.id, bright)
    prof = lib.analyze_profile(p.id)
    rgb = scene(77, exposure=1.08)
    src = save_rgb(rgb, tmp_path / "in" / "dress.png")
    li = load_image(src)
    out, plan, _ = StyleTransferEngine().apply(li, prof, 1.0)
    h, w = rgb.shape[:2]
    dress_in = li.rgb[h // 4 + 10: 3 * h // 4 - 10, w // 3 + 10: w // 2 - 10]
    dress_out = out[h // 4 + 10: 3 * h // 4 - 10, w // 3 + 10: w // 2 - 10]
    clip_in = (dress_in.max(axis=2) >= 0.996).mean()
    clip_out = (dress_out.max(axis=2) >= 0.996).mean()
    assert clip_out <= clip_in + 0.01                                   # không làm cháy váy
    lab = cv2.cvtColor(dress_out, cv2.COLOR_RGB2Lab)
    assert np.hypot(lab[..., 1], lab[..., 2]).mean() < 7                # váy vẫn trắng, không ám vàng
    suit_in = lab_mean(li.rgb[h // 4 + 10: 3 * h // 4 - 10, 3 * w // 4 + 10:])[0]
    suit_out = lab_mean(out[h // 4 + 10: 3 * h // 4 - 10, 3 * w // 4 + 10:])[0]
    assert suit_out >= suit_in * 0.6 - 0.5                              # vùng tối không bị dìm mất chi tiết


def test_skin_stays_natural(warm_profile, tmp_path):
    li = load_image(save_rgb(scene(5), tmp_path / "s.png"))
    out, plan, _ = StyleTransferEngine().apply(li, warm_profile, 1.0)
    h, w = li.rgb.shape[:2]
    patch_in = li.rgb[h // 4 + 10: 3 * h // 4 - 10, w // 5 + 10: w // 3 - 10]
    patch_out = out[h // 4 + 10: 3 * h // 4 - 10, w // 5 + 10: w // 3 - 10]
    L0, a0, b0 = lab_mean(patch_in)
    L1, a1, b1 = lab_mean(patch_out)
    hue = np.degrees(np.arctan2(b1, a1))
    assert 25 <= hue <= 75                                              # vẫn trong dải màu da tự nhiên
    assert L1 - L0 < 12                                                 # không làm trắng da quá mức
    assert np.hypot(a1, b1) > 0.6 * np.hypot(a0, b0)                    # không làm da bệt màu


def test_resolution_orientation_and_no_overwrite(warm_profile, tmp_path):
    rgb = scene(9, 900, 600)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    exif = im.getexif()
    exif[0x0112] = 8
    src = tmp_path / "in" / "portrait.jpg"
    src.parent.mkdir(parents=True)
    im.save(src, exif=exif.tobytes(), quality=95)
    h0 = file_hash(src)
    eng = StyleTransferEngine()
    out_path, plan = eng.apply_file(src, tmp_path / "out" / "portrait_style.jpg", warm_profile, 0.8)
    o = Image.open(out_path)
    assert o.size == (600, 900)                                         # đã xoay đúng, đủ độ phân giải
    assert o.getexif().get(0x0112, 1) == 1
    assert file_hash(src) == h0                                         # ảnh gốc không đổi
    with pytest.raises(ImageSaveError):
        eng.apply_file(src, src, warm_profile, 0.8, overwrite=True)
    assert file_hash(src) == h0
    p2 = unique_output_path(tmp_path / "out", src, "style")
    assert not p2.exists()


def test_16bit_output_kept(warm_profile, tmp_path):
    a16 = (scene(11, 400, 300) * 65535).astype(np.uint16)
    src = tmp_path / "x.tif"
    cv2.imwrite(str(src), cv2.cvtColor(a16, cv2.COLOR_RGB2BGR))
    out_path, _ = StyleTransferEngine().apply_file(src, tmp_path / "x_style.tif", warm_profile, 1.0)
    back = cv2.imread(str(out_path), cv2.IMREAD_UNCHANGED)
    assert back.dtype == np.uint16 and back.shape == (300, 400, 3)


def test_set_consistency_improves(warm_profile, tmp_path):
    """Cùng một cảnh chụp lệch sáng/màu khác nhau -> sau khi áp dụng phong cách, độ chênh giữa các ảnh giảm."""
    eng = StyleTransferEngine()
    variants = [scene(30, exposure=e, cast=c) for e, c in ((0.8, (0, 0, 0.04)), (1.0, (0, 0, 0)), (1.15, (0.03, 0.01, 0)))]
    before = np.array([lab_mean(v) for v in variants])
    after = []
    for i, v in enumerate(variants):
        li = load_image(save_rgb(v, tmp_path / f"v{i}.png"))
        out, _, _ = eng.apply(li, warm_profile, 1.0)
        after.append(lab_mean(out))
    after = np.array(after)
    assert np.ptp(after[:, 0]) < np.ptp(before[:, 0])                   # độ sáng đồng đều hơn
    assert np.ptp(after[:, 2]) <= np.ptp(before[:, 2]) + 0.5


def test_condition_matching_prefers_similar_samples(lib, tmp_path):
    outdoor = [save_rgb(grade(scene(i, exposure=1.05), db=2), tmp_path / "o" / f"o{i}.jpg", quality=95) for i in range(5)]
    indoor = [save_rgb(grade(scene(40 + i, exposure=0.55, green=False), db=24, da=5), tmp_path / "t" / f"t{i}.jpg",
                       quality=95) for i in range(5)]
    p = lib.create_profile("Wedding All")
    lib.add_samples(p.id, outdoor + indoor)
    prof = lib.analyze_profile(p.id)
    eng = StyleTransferEngine()
    li = load_image(save_rgb(grade(scene(77, exposure=0.55, green=False), db=8), tmp_path / "in" / "tung.png"))
    _, plan, _ = eng.apply(li, prof, 1.0)
    assert plan.matching["mode"] == "condition"
    assert all(t["file"].startswith("t") for t in plan.matching["top"])  # ưu tiên ảnh mẫu trong nhà


def test_tone_lut_monotonic_and_safe():
    lut_x, lut_y = tone_lut({"x": [0, 20, 50, 80, 100], "y": [0, 35, 70, 99, 100]})
    assert np.all(np.diff(lut_y) >= 0)
    assert lut_y[-1] <= 100 and lut_y[0] >= 0
    i90 = np.searchsorted(lut_x, 90)
    assert lut_y[i90] <= 50 + 0.5 * lut_x[i90] + 1e-3                                 # vùng sáng chỉ dùng ≤50% khoảng trống


def test_save_after_apply_valid_jpeg(warm_profile, new_image, tmp_path):
    li = load_image(new_image)
    out, _, _ = StyleTransferEngine().apply(li, warm_profile, 1.0)
    p = save_image(out, tmp_path / "res" / "a.jpg", source=li)
    assert load_image(p).rgb.shape == li.rgb.shape


def test_strip_render_matches_full_render(warm_profile, monkeypatch):
    """Render theo dải (ảnh lớn) phải cho kết quả như render một lần."""
    from loop_style.engine import TraditionalBackend
    rgb = scene(12, 900, 700)
    eng = StyleTransferEngine()
    prep = eng.prepare(rgb)
    plan = eng.plan(prep, warm_profile)
    full = eng.render(rgb, plan, prep, 1.0)
    monkeypatch.setattr(TraditionalBackend, "STRIP_PIXELS", 900 * 150)
    strips = eng.render(rgb, plan, prep, 1.0)
    assert np.abs(full - strips).max() < 2e-3
