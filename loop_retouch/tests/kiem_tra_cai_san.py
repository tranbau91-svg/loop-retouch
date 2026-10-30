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
    loi = so_sanh(hien, chuan, "Cài sẵn khớp ảnh chuẩn")
    # lượt 2: qua TOÀN BỘ phần mở rộng của Loop Retouch (mặt nạ, dáng, xoá, tắt nhóm… gắn vào lõi) – khi không dùng
    # tính năng mới, ảnh phải y hệt
    import tempfile
    os.environ.setdefault("LOOP_RETOUCH_DU_LIEU", tempfile.mkdtemp())
    import loop_retouch  # noqa: F401
    loi |= so_sanh({os.path.basename(a): chay(a) for a in anh}, chuan, "Qua phần mở rộng Loop Retouch")
    return loi


def so_sanh(hien, chuan, nhan):
    # chỉ so những cài sẵn đã có ảnh chuẩn; cài sẵn người dùng tạo sau được liệt kê riêng
    co = [(a, f, h) for a, v in hien.items() for f, h in v.items() if f in chuan.get(a, {})]
    moi = sorted({f for a, v in hien.items() for f in v if f not in chuan.get(a, {})})
    sai = [(a, f) for a, f, h in co if chuan[a][f] != h]
    print(f"{nhan}: {len(co) - len(sai)}/{len(co)}")
    for a, f in sai:
        print("  KHÁC:", a, f)
    if moi:
        print("  Cài sẵn mới (chưa có ảnh chuẩn, không so):", ", ".join(moi))
    return 1 if sai else 0


if __name__ == "__main__":
    sys.exit(main())
