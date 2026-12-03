"""ĐO (1) KHỬ NHIỄU của Evoto ngoài người: tầng chi tiết rất nhỏ (σ ~ cạnh dài/3000) và màu (a, b) – hệ số hồi quy
theo độ đậm |chi tiết| / nhiễu ảnh; (2) DA THÂN (cổ, ngực, tay) sáng / màu theo KHOẢNG CÁCH tới cằm (đơn vị bề rộng
mặt), dùng phân vùng selfie của Loop (lớp da thân – liền mạch cả người). Chỉ ảnh HỌC. Ra: do_nhieu_co.json"""
import json, os, glob, pickle, sys
GOC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(GOC))
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cv2, numpy as np
import loop_retouch as lr, loi_chinh_anh as ca, lop_chinh as lc
KT = {os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]}
Z = [0, 0.5, 1, 1.5, 2, 3, 4, 6, 99]
KC = [0, 0.4, 0.8, 1.5, 2.5, 4, 99]


def g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.5, s))


def main():
    tu = {k: np.zeros(len(Z) - 1) for k in "Lab"}; mau = {k: np.zeros(len(Z) - 1) for k in "Lab"}
    anh_k = []
    than = {i: [] for i in range(len(KC) - 1)}
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        if ten in KT:
            continue
        z = np.load(p); mats0 = pickle.loads(z["mats"].tobytes()); lech = z["lech"] / 10
        A0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"); B0 = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
        H, W = A0.shape[:2]; s1 = max(H, W) / 3000
        A = cv2.cvtColor(A0.astype(np.float32) / 255, cv2.COLOR_BGR2LAB); B = cv2.cvtColor(B0.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        mats = lr._mats_day_du(A0)
        nguoi = lc._mat_na_nguoi_cu(mats, W, H, (1, 2, 3, 4, 5)) > 0.3 if mats else np.zeros((H, W), bool)
        ngoai = ~cv2.dilate(nguoi.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool) & (lech < 1.5)
        # (1) khử nhiễu
        if ngoai.sum() > 20000:
            for c, k in enumerate("Lab"):
                s = s1 * (1.0 if k == "L" else 1.5)
                DA, DB = (A[..., c] - g(A[..., c], s))[ngoai], (B[..., c] - g(B[..., c], s))[ngoai]
                sd = 1.4826 * float(np.median(np.abs(DA))) + 1e-4
                zi = np.clip(np.searchsorted(Z, np.abs(DA) / sd) - 1, 0, len(Z) - 2)
                np.add.at(tu[k], zi, DA * DB); np.add.at(mau[k], zi, DA * DA)
                if k == "L":
                    anh_k.append((sd, float((DA * DB).sum() / max((DA * DA).sum(), 1e-9))))
        # (2) da thân theo khoảng cách tới cằm
        if mats:
            da_than = lc._mat_na_nguoi_cu(mats, W, H, (2,)) > 0.5
            da_mat = lc._mat_na_nguoi_cu(mats, W, H, (3,)) > 0.3
            da_than &= ~cv2.dilate(da_mat.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & (lech < 1.5)
            if da_than.sum() > 3000:
                kc = np.full((H, W), 99.0, np.float32)
                for f in mats0:
                    if f.get("lm") is None or f["box"][2] < 60:
                        continue
                    lm = np.asarray(f["lm"])[:, :2]; cx, cy = lm[152]
                    yy, xx = np.mgrid[0:H:4, 0:W:4]
                    d = cv2.resize((np.hypot(xx - cx, yy - cy) / f["box"][2]).astype(np.float32), (W, H))
                    kc = np.minimum(kc, d)
                nen_dL = float(np.median((B[..., 0] - A[..., 0])[ngoai])) if ngoai.sum() > 5000 else 0.0
                for i in range(len(KC) - 1):
                    m = da_than & (kc >= KC[i]) & (kc < KC[i + 1])
                    if m.sum() > 800:
                        than[i].append([float(np.mean(B[..., c][m] - A[..., c][m])) - (nen_dL if c == 0 else 0) for c in range(3)])
        print(ten, flush=True)
    kq = {"z": [(Z[i] + min(Z[i + 1], 8)) / 2 for i in range(len(Z) - 1)],
          "k": {k: [round(float(tu[k][i] / max(mau[k][i], 1e-9)), 3) for i in range(len(Z) - 1)] for k in "Lab"},
          "anh_k": anh_k,
          "than": {f"{KC[i]}-{KC[i+1]}": (np.median(np.array(v), 0).round(2).tolist() if v else None, len(v)) for i, v in than.items()}}
    json.dump(kq, open(GOC + "/do_nhieu_co.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in kq.items() if k != "anh_k"}, indent=1))
    a = np.array(anh_k); print("tương quan k~nhiễu", np.corrcoef(np.log(a[:, 0]), a[:, 1])[0, 1].round(2), "hệ số", np.polyfit(np.log(a[:, 0]), a[:, 1], 1).round(3), "nhiễu pv", np.percentile(a[:, 0], [10, 50, 90]).round(3))


if __name__ == "__main__":
    main()
