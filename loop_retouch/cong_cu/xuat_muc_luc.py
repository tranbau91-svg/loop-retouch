#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Phía XUẤT BẢN gói mẫu Màu AI (máy / phiên Claude soạn gói chạy file này).

  python cong_cu/xuat_muc_luc.py <thư mục nguồn> [--ten "Tên nguồn"]
  python cong_cu/xuat_muc_luc.py --khoa                 # in danh sách thông số được phép dùng trong gói

Kiểm tra từng gói *.json trong thư mục nguồn bằng ĐÚNG bộ lọc mà Loop Retouch dùng khi cài, rồi ghi muc_luc.json
(tên file, phiên bản, số mẫu, sha256). Gói lỗi không được đưa vào mục lục. Không sửa file gói.
Loop Retouch chỉ tải lại gói khi 'phien_ban' trong gói TĂNG – sửa gói thì nhớ tăng phiên bản.
"""
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cap_nhat_mau as cnm  # noqa: E402


def main(argv):
    if "--khoa" in argv:
        print("\n".join(cnm.khoa_duoc_phep()))
        return 0
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    tm = argv[0]
    ten = argv[argv.index("--ten") + 1] if "--ten" in argv else os.path.basename(os.path.normpath(tm))
    ds, loi = [], 0
    for f in sorted(os.listdir(tm)):
        if not cnm._TEN_TEP.match(f) or f == "muc_luc.json":
            continue
        b = open(os.path.join(tm, f), "rb").read()
        try:
            g, canh = cnm.lam_sach_goi(json.loads(b.decode("utf-8")))
        except ValueError as e:
            g, canh = None, [f"JSON lỗi: {e}"]
        if g is None or len(b) > cnm.CO_TOI_DA:
            loi += 1
            print(f"✗ {f}: {'; '.join(canh[-3:]) or 'quá lớn'}")
            continue
        for c in canh:
            print(f"  ! {f}: {c}")
        ds.append({"tep": f, "goi": g["goi"], "phien_ban": g["phien_ban"], "so_mau": len(g["mau"]),
                   "sha256": hashlib.sha256(b).hexdigest(), "mo_ta": g["ghi_chu"][:200]})
        print(f"✓ {f}: {g['goi']} v{g['phien_ban']} – {len(g['mau'])} mẫu")
    ml = {"ten_nguon": ten, "cap_nhat": time.strftime("%Y-%m-%d %H:%M:%S"), "goi": ds}
    with open(os.path.join(tm, "muc_luc.json"), "w", encoding="utf-8") as fh:
        json.dump(ml, fh, ensure_ascii=False, indent=1)
    print(f"Đã ghi muc_luc.json: {len(ds)} gói" + (f", {loi} gói lỗi bị bỏ" if loi else ""))
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
