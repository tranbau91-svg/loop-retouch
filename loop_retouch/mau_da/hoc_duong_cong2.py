"""HỌC ĐƯỜNG CONG DA v2 – theo ĐỘ SẦN TẠI CHỖ: Evoto làm mạnh ở mảng da sần (sẹo mụn, lỗ chân lông to, nếp nhăn),
nhẹ ở da mịn; chi tiết đậm riêng lẻ (nốt ruồi, viền) giữ. Với mỗi tầng chi tiết (3 cỡ theo fw):
  độ sần tại chỗ  s = sqrt(G(D², fw/12))   (độ lệch chuẩn chi tiết trong cửa sổ ~fw/6, đơn vị L*)
  độ đậm điểm     z = |D| / s
  hệ số           k(s, z) = Σ(sau·trước) / Σ(trước²)   gom theo ô (s, z) trên mọi điểm da của ảnh HỌC.
Ra: da_moi_hoc.json (giữ tông da đã học ở bản 1) – bảng 2 chiều k[tầng][ô s][ô z]."""
import json, os, glob, pickle
import cv2, numpy as np

GOC = os.path.dirname(os.path.abspath(__file__))
KT = {os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]}
CO = (1.0 / 300, 1.0 / 150, 1.0 / 80, 1.0 / 40)
S = [0, 0.15, 0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0, 3.0, 4.5, 99]       # độ sần tại chỗ (L*)
Z = [0, 0.75, 1.5, 2.25, 3, 4, 6, 99]


def g(x, s):
    return cv2.GaussianBlur(x, (0, 0), max(0.5, s))


def main():
    tu = np.zeros((len(CO), len(S) - 1, len(Z) - 1)); mau = np.zeros_like(tu); dem = np.zeros_like(tu)
    for p in sorted(glob.glob(GOC + "/cap2/*.npz")):
        ten = os.path.basename(p)[:-4]
        if ten in KT:
            continue
        z = np.load(p); mats = pickle.loads(z["mats"].tobytes()); lech = z["lech"] / 10
        A0, B0 = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"), cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
        for f in mats:
            fw = f["box"][2]
            if fw < 120 or f.get("fp") is None:
                continue
            x0, y0, x1, y1, n = f["fp"]; n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
            da = np.isin(n, (1, 10)) & (lech[y0:y1, x0:x1] < 1.5)
            da = cv2.erode(da.astype(np.uint8), np.ones((max(3, int(fw / 50)),) * 2, np.uint8)).astype(bool)
            if da.sum() < 2000:
                continue
            LA = cv2.cvtColor(A0[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
            LB = cv2.cvtColor(B0[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
            daf = da.astype(np.float32)
            for ci, cf in enumerate(CO):
                s = fw * cf
                DA = g(LA, s) - g(LA, 2.2 * s); DB = g(LB, s) - g(LB, 2.2 * s)
                w = g(daf, fw / 12) + 1e-4
                san = np.sqrt(g(DA * DA * daf, fw / 12) / w)
                si = np.clip(np.searchsorted(S, san[da]) - 1, 0, len(S) - 2)
                zi = np.clip(np.searchsorted(Z, (np.abs(DA) / np.maximum(san, 1e-3))[da]) - 1, 0, len(Z) - 2)
                a, b = DA[da], DB[da]
                np.add.at(tu[ci], (si, zi), a * b); np.add.at(mau[ci], (si, zi), a * a); np.add.at(dem[ci], (si, zi), 1)
        print(ten, flush=True)
    k = np.where(dem > 300, tu / np.maximum(mau, 1e-9), np.nan)
    # ô thiếu dữ liệu: lấy theo ô s gần nhất có dữ liệu (cùng z)
    for ci in range(len(CO)):
        for zi in range(len(Z) - 1):
            col = k[ci, :, zi]
            ok = np.where(~np.isnan(col))[0]
            if len(ok):
                k[ci, :, zi] = np.interp(np.arange(len(col)), ok, col[ok])
            else:
                k[ci, :, zi] = 1.0
    h = json.load(open(GOC + "/hoc_da_moi.json"))
    h.update({"phien_ban": 2, "co": list(CO),
              "s": [(S[i] + min(S[i + 1], 6)) / 2 for i in range(len(S) - 1)],
              "zz": [(Z[i] + min(Z[i + 1], 8)) / 2 for i in range(len(Z) - 1)],
              "k2": [[[round(float(v), 3) for v in row] for row in k[ci]] for ci in range(len(CO))],
              "dem2": [[[int(v) for v in row] for row in dem[ci]] for ci in range(len(CO))]})
    json.dump(h, open(GOC + "/hoc_da_moi.json", "w"), ensure_ascii=False, indent=1)
    for ci in range(len(CO)):
        print("tầng", ci)
        for si in range(len(S) - 1):
            print(f"  sần {S[si]:4.2f}-{S[si+1]:4.2f} n={int(dem[ci,si].sum()):9d}", [round(float(v), 2) for v in k[ci, si]])


if __name__ == "__main__":
    main()
