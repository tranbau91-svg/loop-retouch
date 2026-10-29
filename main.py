"""Loop AI Style Learning – điểm khởi chạy.

  python main.py                         mở giao diện
  python main.py --check                 kiểm tra môi trường
  python main.py list                    liệt kê hồ sơ
  python main.py create "Loop Film Warm"
  python main.py add "Loop Film Warm" anh1.jpg thu_muc_mau/
  python main.py analyze "Loop Film Warm" [--force]
  python main.py show "Loop Film Warm"
  python main.py apply "Loop Film Warm" anh_moi.jpg thu_muc/ --out xuat/ [--strength 80]
  python main.py backup out.loopstyle [ten_ho_so ...]
  python main.py restore file.loopstyle
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
# OpenCV in cảnh báo vô hại của YuNet ("setPreferableTarget…") ra Terminal -> chỉ hiện lỗi thật
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")


def _check() -> int:
    import platform
    print(f"Python {platform.python_version()} ({sys.executable})")
    ok = True
    for mod, need in (("numpy", True), ("cv2", True), ("PIL", True), ("PySide6", True), ("rawpy", False)):
        try:
            m = __import__(mod)
            print(f"  ✓ {mod} {getattr(m, '__version__', '')}")
        except Exception as e:
            print(f"  {'✗' if need else '–'} {mod}: {e}" + ("" if need else " (tuỳ chọn: đọc RAW)"))
            ok = ok and not need
    from loop_style.config import app_dir
    from loop_style.regions import _yunet_path
    yp = _yunet_path()
    print(f"  Phát hiện mặt: {'YuNet ' + str(yp) if yp else 'Haar cascade (chưa có YuNet – kém chính xác hơn)'}")
    print(f"  Dữ liệu hồ sơ: {app_dir()}")
    return 0 if ok else 1


def _profile(lib, name):
    from loop_style.storage import StorageError
    p = lib.store.find_by_name(name)
    if p is None:
        raise StorageError(f"Không có hồ sơ '{name}'")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Loop AI Style Learning")
    ap.add_argument("--check", action="store_true", help="kiểm tra môi trường")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list")
    sp = sub.add_parser("create")
    sp.add_argument("name")
    sp = sub.add_parser("add")
    sp.add_argument("name")
    sp.add_argument("paths", nargs="+")
    sp = sub.add_parser("analyze")
    sp.add_argument("name")
    sp.add_argument("--force", action="store_true")
    sp = sub.add_parser("show")
    sp.add_argument("name")
    sp = sub.add_parser("apply")
    sp.add_argument("name")
    sp.add_argument("inputs", nargs="+")
    sp.add_argument("--out", required=True)
    sp.add_argument("--strength", type=float, default=None, help="0–100 (mặc định: thiết lập của hồ sơ)")
    sp = sub.add_parser("backup")
    sp.add_argument("out")
    sp.add_argument("names", nargs="*")
    sp = sub.add_parser("restore")
    sp.add_argument("file")
    a = ap.parse_args(argv)

    from loop_style.config import setup_logging
    setup_logging()
    if a.check:
        return _check()
    if a.cmd is None:
        from loop_style.ui.app import run_app
        return run_app()

    from loop_style.library import StyleLibrary, expand_paths
    lib = StyleLibrary()
    try:
        if a.cmd == "list":
            for s in lib.list_profiles():
                print(f"{s['name']:<32} {s['samples']:>4} ảnh  {s['status']:<15} tin cậy: {s.get('confidence') or '–'}")
        elif a.cmd == "create":
            print("Đã tạo:", lib.create_profile(a.name).name)
        elif a.cmd == "add":
            rep = lib.add_samples(_profile(lib, a.name).id, a.paths)
            print(f"Thêm {len(rep['added'])}, trùng {len(rep['duplicates'])}, không hỗ trợ {len(rep['unsupported'])}, "
                  f"lỗi {len(rep['errors'])}")
            for e in rep["errors"]:
                print("  lỗi:", e)
        elif a.cmd == "analyze":
            p = lib.analyze_profile(_profile(lib, a.name).id, lambda d, t, n: print(f"\r{d}/{t} {n:<40}", end=""),
                                    force=a.force)
            print(f"\nTrạng thái: {p.status} · tin cậy: {p.confidence.get('level')}")
            for w in p.warnings:
                print("  ⚠", w)
        elif a.cmd == "show":
            from loop_style.describe import feature_rows
            p = _profile(lib, a.name)
            print(f"{p.name} · {len(p.samples)} ảnh · {p.status} · cập nhật {p.updated_at}")
            print("Độ tin cậy:", p.confidence)
            for w in p.warnings:
                print("  ⚠", w)
            for grp, label, med, rng, n in feature_rows(p):
                print(f"  [{grp}] {label}: {med}  ({rng}, n={n})")
        elif a.cmd == "apply":
            from loop_style.describe import plan_lines
            from loop_style.engine import StyleTransferEngine, unique_output_path
            from loop_style.image_io import load_image, save_image
            p = _profile(lib, a.name)
            eng = StyleTransferEngine()
            strength = None if a.strength is None else a.strength / 100.0
            for f in expand_paths(a.inputs):
                li = load_image(f)
                out, plan, _ = eng.apply(li, p, strength)
                dst = unique_output_path(a.out, f, p.name.replace(" ", "_"), ".tif" if li.bit_depth == 16 else ".jpg")
                save_image(out, dst, source=li)
                print(f"✓ {f.name} -> {dst}")
                for line in plan_lines(plan):
                    print("    ", line)
        elif a.cmd == "backup":
            ids = [_profile(lib, n).id for n in a.names] if a.names else [s["id"] for s in lib.list_profiles()]
            print("Đã sao lưu:", lib.export_profiles(ids, a.out))
        elif a.cmd == "restore":
            print("Đã khôi phục:", ", ".join(p.name for p in lib.import_profiles(a.file)))
    except Exception as e:
        print("Lỗi:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
