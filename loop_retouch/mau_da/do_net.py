"""ĐO ĐỘ NÉT Evoto so với màu Loop (cùng ảnh, đã căn): 4 tầng chi tiết của Loop (_bang_tan: nhỏ, kết cấu, độ rõ, vùng
lớn – thang theo cạnh dài ảnh) ở phần KHÔNG PHẢI DA mặt, bỏ chỗ Evoto bóp hình. Hệ số k = Σ(sau·trước)/Σ(trước²)
(1 = giữ nguyên, 1.3 = tăng 30 %), đo riêng chỗ có cạnh rõ / chỗ phẳng và theo vùng nét / vùng mờ hậu cảnh.
Ra: do_net.jsonl (mỗi ảnh một dòng) + bảng tóm tắt."""
import json, os, sys, glob, pickle
GOC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(GOC))
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cv2, numpy as np
import loi_chinh_anh as ca
KT = {os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]}
ra = open(GOC + "/do_net.jsonl", "w")
for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
    ten = os.path.basename(p)[:-4]
    z = np.load(p); mats = pickle.loads(z["mats"].tobytes()); lech = z["lech"] / 10
    A = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"); B = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
    H, W = A.shape[:2]; ty = max(H, W) / ca.CANH_DAI_IN
    LA = cv2.cvtColor(A.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0] / 100
    LB = cv2.cvtColor(B.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0] / 100
    bo = (lech >= 1.5)
    for f in mats:                                  # bỏ da mặt (đã có Da mới lo)
        if f.get("fp") is not None:
            x0, y0, x1, y1, n = f["fp"]; n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
            bo[y0:y1, x0:x1] |= np.isin(n, (1, 10, 14))
    m = ~cv2.dilate(bo.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    m[:20], m[-20:], m[:, :20], m[:, -20:] = False, False, False, False
    da, db = ca._bang_tan(LA, ty), ca._bang_tan(LB, ty)
    canh = ca._mat_na_canh(LA * 255, 35, ty) > 0.5
    # vùng nét / mờ (hậu cảnh xoá phông): năng lượng chi tiết nhỏ cục bộ
    nang = cv2.GaussianBlur(np.abs(da[0]), (0, 0), 12 * ty)
    net = nang > np.percentile(nang[m], 60)
    r = {"anh": ten, "kiem_tra": ten in KT}
    for i in range(4):
        for ten_v, v in (("tat", m), ("canh", m & canh), ("phang", m & ~canh), ("vung_net", m & net), ("vung_mo", m & ~net)):
            a, b = da[i][v], db[i][v]
            r[f"d{i+1}_{ten_v}"] = round(float((a * b).sum() / max((a * a).sum(), 1e-9)), 3) if v.sum() > 5000 else None
    r["net_truoc"] = round(float(np.std(da[0][m]) * 1000), 3)
    ra.write(json.dumps(r) + "\n"); ra.flush(); print(ten, {k: v for k, v in r.items() if k.endswith("_tat")}, flush=True)
