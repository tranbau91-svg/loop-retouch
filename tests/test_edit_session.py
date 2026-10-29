"""EditSession: non-destructive, undo/redo, cache, preview khớp export, sidecar, xuất file, bảo vệ ảnh gốc."""
from __future__ import annotations

import cv2
import numpy as np
import pytest
from PIL import Image

from conftest import file_hash, save_rgb, scene
from loop_style.edit import EditSession, History, OpContext, default_ops
from loop_style.edit.ops.base import Operation, OpError, Param
from loop_style.image_io import LoadedImage, load_image


def _session(w=1200, h=800, **kw):
    li = LoadedImage(rgb=scene(1, w, h), path="/nonexistent/x.jpg")
    return EditSession(li, default_ops(), **kw)


def test_defaults_are_identity():
    s = _session()
    out = s.render_preview()
    assert np.array_equal(out, s.proxy)
    full = s.render_full()
    assert np.array_equal(full, s.source.rgb)
    assert full is not s.source.rgb                       # không trả về chính mảng gốc để người khác sửa


def test_source_is_read_only():
    s = _session()
    with pytest.raises(ValueError):
        s.source.rgb[0, 0, 0] = 1.0


def test_undo_redo_restores_exact_params_and_pixels():
    s = _session()
    s.set("light", {"exposure": 0.7}, label="exp")
    a = s.render_preview().copy()
    s.set("light", {"contrast": 40}, label="con")
    b = s.render_preview().copy()
    assert not np.array_equal(a, b)
    assert s.undo()
    assert s.params["light"]["contrast"] == 0 and s.params["light"]["exposure"] == 0.7
    assert np.array_equal(s.render_preview(), a)
    assert s.redo()
    assert np.array_equal(s.render_preview(), b)
    s.reset()
    assert not s.is_modified()
    assert np.array_equal(s.render_preview(), s.proxy)
    assert s.undo() and s.params["light"]["contrast"] == 40   # “Về ảnh gốc” cũng hoàn tác được


def test_history_coalesces_same_slider_and_limits():
    h = History({"v": 0}, limit=5)
    for i in range(1, 4):
        h.push("slider A", {"v": i})
    assert len(h) == 2                                     # kéo liên tục -> một bước
    for i in range(10):
        h.push(f"step {i}", {"v": 100 + i})
    assert len(h) == 6 and h.labels()[0] == "Mở ảnh"       # giữ trạng thái gốc + 5 bước gần nhất


def test_cache_reuses_unchanged_stages():
    calls = []

    class Counting(Operation):
        key, label = "count", "Đếm"
        PARAMS = (Param("amount", "Mức", 0.0, 0.0, 1.0),)

        def analyze(self, rgb, p, ctx):
            calls.append("analyze")
            return 1

        def apply(self, rgb, p, state):
            calls.append("apply")
            return rgb * (1 - p["amount"] * 0.1)

    li = LoadedImage(rgb=scene(2, 300, 200), path="/x.jpg")
    ops = [Counting()] + default_ops()
    s = EditSession(li, ops)
    s.set("count", {"amount": 0.5})
    s.render_preview()
    s.set("light", {"exposure": 0.3})
    s.render_preview()
    assert calls == ["analyze", "apply"]                   # bước trước không bị tính lại
    s.set("count", {"amount": 0.6})
    s.render_preview()
    assert calls == ["analyze", "apply", "apply"]          # tham số không phải phân tích -> không phân tích lại


def test_op_error_is_reported_not_fatal():
    s = _session()
    s.set("lut", {"path": "/khong/co/file.cube"})
    s.set("light", {"exposure": 0.5})
    out = s.render_preview()
    assert "lut" in s.errors and "Không tìm thấy" in s.errors["lut"]
    assert not np.array_equal(out, s.proxy)                # các bước khác vẫn chạy
    with pytest.raises(OpError):
        s.set("light", {"exposure": "abc"})


def test_preview_matches_export():
    s = _session(2400, 1600)
    s.set("light", {"exposure": 0.4, "contrast": 25, "highlights": -40, "shadows": 35, "vibrance": 30,
                    "temperature": 15, "hsl_green_s": -30})
    pv = s.render_preview()
    full = s.render_full()
    small = cv2.resize(full, (pv.shape[1], pv.shape[0]), interpolation=cv2.INTER_AREA)
    diff = np.abs(small - pv)
    assert diff.mean() < 0.5 / 255
    assert np.percentile(diff, 99) < 2 / 255


def test_export_resolution_bitdepth_gps_and_source_untouched(tmp_path):
    rgb = scene(3, 900, 600)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    ex = im.getexif()
    ex[0x0112] = 6
    gps = ex.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (10.0, 45.0, 0.0)
    src = tmp_path / "in.jpg"
    im.save(src, exif=ex.tobytes(), quality=95)
    h0 = file_hash(src)
    li = load_image(src)
    s = EditSession(li, default_ops())
    s.set("light", {"exposure": 0.3})
    a = s.export(tmp_path / "out" / "a.jpg")
    b = s.export(tmp_path / "out" / "b.jpg", strip_gps=True)
    oa, ob = Image.open(a), Image.open(b)
    assert oa.size == ob.size == (600, 900)
    assert oa.getexif().get(0x0112, 1) == 1
    assert oa.getexif().get_ifd(0x8825)                     # mặc định giữ nguyên EXIF
    assert not ob.getexif().get_ifd(0x8825)                 # tuỳ chọn xoá GPS
    assert file_hash(src) == h0
    with pytest.raises(Exception):
        s.export(src, overwrite=True)
    assert file_hash(src) == h0


def test_16bit_in_16bit_out(tmp_path):
    a16 = (scene(4, 400, 300) * 65535).astype(np.uint16)
    src = tmp_path / "x.tif"
    cv2.imwrite(str(src), cv2.cvtColor(a16, cv2.COLOR_RGB2BGR))
    s = EditSession(load_image(src), default_ops())
    s.set("light", {"shadows": 30})
    out = s.export(tmp_path / "y.tif")
    back = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    assert back.dtype == np.uint16 and back.shape == (300, 400, 3)


def test_sidecar_roundtrip(tmp_path):
    src = save_rgb(scene(5, 500, 400), tmp_path / "s.jpg", quality=95)
    s = EditSession(load_image(src), default_ops())
    s.set("light", {"exposure": 0.6, "hsl_blue_h": 20})
    a = s.render_preview().copy()
    path = s.save_sidecar()
    assert path.is_file()
    params = EditSession.load_sidecar_params(src)
    s2 = EditSession(load_image(src), default_ops(), params=params)
    assert s2.params == s.params
    assert np.array_equal(s2.render_preview(), a)


def test_style_op_uses_learned_profile(lib, warm_refs, new_image):
    p = lib.create_profile("Warm")
    lib.add_samples(p.id, warm_refs)
    lib.analyze_profile(p.id)
    s = EditSession(load_image(new_image), default_ops(), OpContext(library=lib))
    s.set("style", {"profile_id": p.id, "strength": 100})
    out = s.render_preview()
    lab_in = cv2.cvtColor(s.proxy, cv2.COLOR_RGB2Lab)[..., 2].mean()
    lab_out = cv2.cvtColor(out, cv2.COLOR_RGB2Lab)[..., 2].mean()
    assert lab_out > lab_in + 3 and not s.errors
    assert any("Phong cách" in line for line in s.describe())


def test_sample_full_size_recorded(lib, tmp_path):
    src = save_rgb(scene(6, 1500, 1000), tmp_path / "big.jpg", quality=90)
    p = lib.create_profile("Size")
    lib.add_samples(p.id, [src])
    s = lib.get(p.id).samples[0]
    assert (s.width, s.height) == (1500, 1000)
