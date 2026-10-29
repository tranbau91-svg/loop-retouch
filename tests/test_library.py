"""Hồ sơ phong cách: nhập ảnh, phân tích, lưu/tải lại, bổ sung, loại mẫu, mất file, sao lưu/khôi phục."""
from __future__ import annotations

import shutil

import pytest

from conftest import file_hash, grade, save_rgb, scene
from loop_style.engine import EngineError, StyleTransferEngine
from loop_style.image_io import load_image
from loop_style.library import LibraryError, StyleLibrary
from loop_style.storage import ProfileStore


def test_create_profile_validation(lib):
    lib.create_profile("Loop Wedding Natural")
    with pytest.raises(LibraryError):
        lib.create_profile("loop wedding natural")     # trùng tên (không phân biệt hoa thường)
    with pytest.raises(LibraryError):
        lib.create_profile("   ")
    assert [p["name"] for p in lib.list_profiles()] == ["Loop Wedding Natural"]


def test_import_many_with_duplicates_errors_unsupported(lib, tmp_path, warm_refs):
    d = warm_refs[0].parent
    shutil.copy(warm_refs[0], d / "copy_of_w0.jpg")                    # ảnh trùng nội dung
    save_rgb(scene(5, 200, 150), d / "extra.png")
    save_rgb(scene(6, 200, 150), d / "extra.tif")
    (d / "notes.txt").write_text("không phải ảnh")
    (d / "._w1.jpg").write_bytes(b"metadata macOS")                     # file rác của exFAT
    (d / "broken.jpg").write_bytes(b"\xff\xd8\xff garbage")
    p = lib.create_profile("A")
    rep = lib.add_samples(p.id, [d, d / "notes.txt"])
    assert len(rep["added"]) == 10                                       # 8 jpg + png + tif
    assert len(rep["duplicates"]) == 1
    assert len(rep["errors"]) == 1 and "broken.jpg" in rep["errors"][0]
    assert len(rep["unsupported"]) == 1
    # nhập lại lần nữa -> tất cả là trùng
    rep2 = lib.add_samples(p.id, [d])
    assert not rep2["added"] and len(rep2["duplicates"]) == 11
    prof = lib.get(p.id)
    assert len(prof.samples) == 10 and prof.status == "needs_analysis"
    assert all(s.thumb and s.width and s.height for s in prof.samples)


def test_analyze_extracts_real_features(lib, warm_refs):
    p = lib.create_profile("Warm")
    lib.add_samples(p.id, warm_refs)
    prof = lib.analyze_profile(p.id)
    assert prof.status == "ready"
    assert all(s.status == "ok" and s.features for s in prof.samples)
    f = prof.samples[0].features
    for grp in ("color", "light", "skin", "regions", "detail", "conditions"):
        assert grp in f
    # các ảnh mẫu được grade +12 b* -> đặc trưng phải phản ánh tông ấm thật
    assert prof.aggregate["color.lab_mean"]["median"][2] > 12
    assert prof.aggregate["light.L_pct"]["n"] == 8
    assert prof.recommended["grading"]["midtones"][1] is not None
    assert prof.learned_model is None                                    # không giả vờ đã train mô hình
    assert prof.confidence["level"] in ("trung bình", "cao")


def test_low_confidence_with_few_samples(lib, warm_refs):
    p = lib.create_profile("Few")
    lib.add_samples(p.id, warm_refs[:2])
    prof = lib.analyze_profile(p.id)
    assert prof.confidence["level"] == "rất thấp"
    assert any("KHÔNG đủ" in w for w in prof.warnings)


def test_persistence_across_restart(isolated_home, warm_refs):
    lib1 = StyleLibrary(ProfileStore())
    p = lib1.create_profile("Loop Film Warm")
    lib1.add_samples(p.id, warm_refs)
    prof1 = lib1.analyze_profile(p.id)
    lib1.save_settings(p.id, {"strength": 65}, confirm=True)
    del lib1
    lib2 = StyleLibrary(ProfileStore())                                  # mô phỏng mở lại phần mềm
    prof2 = lib2.store.find_by_name("Loop Film Warm")
    assert prof2 is not None and prof2.status == "ready"
    assert prof2.aggregate == prof1.aggregate
    assert prof2.settings["strength"] == 65 and prof2.settings["confirmed"]
    assert len(prof2.samples) == 8 and all(s.features for s in prof2.samples)
    # vẫn dùng được để áp dụng
    out, plan, _ = StyleTransferEngine().apply(load_image(warm_refs[0]), prof2, 1.0)
    assert out.shape == load_image(warm_refs[0]).rgb.shape


def test_add_more_samples_and_reanalyze_incrementally(lib, warm_refs, tmp_path):
    p = lib.create_profile("Inc")
    lib.add_samples(p.id, warm_refs[:4])
    prof = lib.analyze_profile(p.id)
    first = {s.id: s.analyzed_at for s in prof.samples}
    assert prof.confidence["n"] == 4
    lib.add_samples(p.id, warm_refs[4:])
    prof = lib.analyze_profile(p.id)
    assert prof.confidence["n"] == 8
    for s in prof.samples:
        if s.id in first:
            assert s.analyzed_at == first[s.id]                         # mẫu cũ không phân tích lại
    prof = lib.analyze_profile(p.id, force=True)
    assert prof.confidence["n"] == 8


def test_exclude_and_remove_samples(lib, warm_refs, tmp_path):
    cold = save_rgb(grade(scene(50), db=-20), tmp_path / "wrong" / "cold.jpg", quality=95)
    p = lib.create_profile("Ex")
    lib.add_samples(p.id, warm_refs + [cold])
    prof = lib.analyze_profile(p.id)
    cold_id = next(s.id for s in prof.samples if s.path.endswith("cold.jpg"))
    assert cold_id in prof.confidence["outliers"]                       # ảnh sai phong cách bị phát hiện
    before = prof.aggregate["color.lab_mean"]["median"][2]
    prof = lib.set_excluded(p.id, [cold_id], True)
    assert prof.confidence["n"] == 8
    assert prof.aggregate["color.lab_mean"]["median"][2] >= before
    prof = lib.set_excluded(p.id, [cold_id], False)
    assert prof.confidence["n"] == 9
    h = file_hash(cold)
    thumb = next(s.thumb for s in prof.samples if s.id == cold_id)
    prof = lib.remove_samples(p.id, [cold_id])
    assert len(prof.samples) == 8
    assert cold.exists() and file_hash(cold) == h                       # file gốc không bị xoá/sửa
    from pathlib import Path
    assert not Path(thumb).exists()


def test_empty_profile_and_engine_refuses(lib, new_image):
    p = lib.create_profile("Empty")
    prof = lib.analyze_profile(p.id)
    assert prof.status == "empty"
    with pytest.raises(EngineError):
        StyleTransferEngine().apply(load_image(new_image), prof, 1.0)


def test_corrupt_sample_does_not_break_profile(lib, warm_refs):
    p = lib.create_profile("Corrupt")
    lib.add_samples(p.id, warm_refs[:4])
    warm_refs[0].write_bytes(b"\xff\xd8\xff corrupted after import")       # file bị hỏng sau khi thêm
    prof = lib.analyze_profile(p.id)
    bad = [s for s in prof.samples if s.status == "error"]
    assert len(bad) == 1 and bad[0].error
    assert prof.status == "ready" and prof.confidence["n"] == 3


def test_missing_samples_and_relink(lib, warm_refs, tmp_path):
    p = lib.create_profile("Move")
    lib.add_samples(p.id, warm_refs[:4])
    lib.analyze_profile(p.id)
    moved_dir = tmp_path / "moved"
    moved_dir.mkdir()
    shutil.move(str(warm_refs[0]), moved_dir / warm_refs[0].name)
    prof = lib.get(p.id)
    assert lib.refresh_missing(prof) == 1
    lib.store.save(prof)
    prof = lib.analyze_profile(p.id)                                   # vẫn chạy, giữ đặc trưng cũ
    assert sum(s.status == "missing" for s in prof.samples) == 1
    assert prof.confidence["n"] == 4 and any("di chuyển" in w for w in prof.warnings)
    assert lib.relink(p.id, moved_dir) == 1
    prof = lib.get(p.id)
    assert all(s.status == "ok" for s in prof.samples)


def test_backup_and_restore(lib, warm_refs, tmp_path):
    p = lib.create_profile("Loop Skin Clean")
    lib.add_samples(p.id, warm_refs[:5])
    prof = lib.analyze_profile(p.id)
    bk = lib.export_profiles([p.id], tmp_path / "bk" / "skin")
    assert bk.suffix == ".loopstyle" and bk.exists()
    restored = lib.import_profiles(bk)
    assert len(restored) == 1
    r = restored[0]
    assert r.id != p.id and r.name == "Loop Skin Clean (2)"
    assert r.aggregate == prof.aggregate and len(r.samples) == 5
    assert all(s.thumb for s in r.samples)
    with pytest.raises(LibraryError):
        lib.import_profiles(warm_refs[0])                               # không phải file sao lưu


def test_mixed_conditions_detected(lib, tmp_path):
    outdoor = [save_rgb(grade(scene(i, exposure=1.05), db=4), tmp_path / "o" / f"o{i}.jpg", quality=95)
               for i in range(5)]
    indoor = [save_rgb(grade(scene(20 + i, exposure=0.55, green=False), db=26, da=6), tmp_path / "t" / f"t{i}.jpg",
                       quality=95) for i in range(5)]
    p = lib.create_profile("Mixed")
    lib.add_samples(p.id, outdoor + indoor)
    prof = lib.analyze_profile(p.id)
    assert prof.confidence["mixed_conditions"]
    assert any("điều kiện ánh sáng" in w for w in prof.warnings)
