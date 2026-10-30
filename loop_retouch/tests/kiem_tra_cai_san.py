"""Kiểm tra hồi quy: mọi cài sẵn trong CAI SAN của Loop Retouch phải cho ra ảnh Y HỆT ảnh chuẩn.
Ảnh chuẩn ghi từ phần mềm chỉnh ảnh gốc ngày 30/10/2026 -> chứng minh lõi sao chép xử lý giống hệt bản gốc.

  python tests/kiem_tra_cai_san.py --ghi   <anh1> <anh2> ...   # ghi "ảnh chuẩn" (mã băm) trước khi sửa
  python tests/kiem_tra_cai_san.py         <anh1> <anh2> ...   # so lại sau khi sửa

Chỉ lưu mã băm (không lưu ảnh khách) vào tests/chuan_cai_san.json.
"""
import hashlib, json, os, sys

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, GOC)
import loi_chinh_anh as ca  # noqa: E402

TEP = os.path.join(GOC, "tests", "chuan_cai_san.json")


def chay(duong):
    img = ca.doc_anh_bytes(open(duong, "rb").read(), os.path.basename(duong))
    img = ca.thu_nho(img, 1800)
    mats = ca.nhan_dien_vai(img, ca.tim_mat(img, ca.THU_MUC_GOC), ca.THU_MUC_GOC)
    mats = ca.phan_vung_nguoi(img, mats, ca.THU_MUC_GOC)
    mats = ca.phan_vung_than(img, mats, ca.THU_MUC_GOC)
    kq = {}
    for f in sorted(os.listdir(ca.THU_MUC_CONG_THUC)):
        if not f.endswith(".json") or f.startswith(("_MAY_IN", ".")):
            continue
        p = ca.doc_tham_so(json.load(open(os.path.join(ca.THU_MUC_CONG_THUC, f), encoding="utf-8")))
        out = ca.chinh(img.copy(), [dict(m) for m in mats], p)
        kq[f] = hashlib.md5(out.tobytes()).hexdigest()
    return kq


def main():
    ghi = "--ghi" in sys.argv
    anh = [a for a in sys.argv[1:] if a != "--ghi"]
    hien = {os.path.basename(a): chay(a) for a in anh}
    if ghi:
        json.dump(hien, open(TEP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("Đã ghi ảnh chuẩn:", sum(len(v) for v in hien.values()), "kết quả")
        return 0
    chuan = json.load(open(TEP, encoding="utf-8"))
    sai = [(a, f) for a, v in hien.items() for f, h in v.items() if chuan.get(a, {}).get(f) != h]
    tong = sum(len(v) for v in hien.values())
    print(f"Cài sẵn khớp ảnh chuẩn: {tong - len(sai)}/{tong}")
    for a, f in sai:
        print("  KHÁC:", a, f)
    return 1 if sai else 0


if __name__ == "__main__":
    sys.exit(main())
