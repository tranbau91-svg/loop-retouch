"""Kiểm tra đường da mới trên 10 ảnh GIỮ RIÊNG (không dùng khi học): màu Loop (chưa làm da) -> + da mới, so với Evoto
trong vùng da mặt (sai khác màu ΔE76 trung vị, sáng L, và tỉ lệ độ mạnh chi tiết theo 3 cỡ so với Evoto).
Ra: số đo + tờ so sánh 100 % (Loop chưa làm da | Loop da mới | Evoto)."""
import json, os, sys, glob, pickle
GOC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(GOC))
import cv2, numpy as np, da_moi
KT = [os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]]
tat = len(sys.argv) > 1 and sys.argv[1] == "tat"
o, tong = [], []
for ten in KT:
    z = np.load(f"{GOC}/cap2/{ten}.npz"); mats = pickle.loads(z["mats"].tobytes()); lech = z["lech"] / 10
    A = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"); B = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
    C = da_moi.ap(A, mats, {"da_moi": 100, "dm_min": float(os.environ.get("DM_MIN", 100))})
    for i, f in enumerate(mats):
        fw = f["box"][2]
        if fw < 120 or f.get("fp") is None: continue
        x0, y0, x1, y1, n = f["fp"]; n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        m = np.isin(n, (1, 10)) & (lech[y0:y1, x0:x1] < 1.5)
        m = cv2.erode(m.astype(np.uint8), np.ones((max(3, int(fw / 50)),) * 2, np.uint8)).astype(bool)
        if m.sum() < 2000: continue
        lab = [cv2.cvtColor(X[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB) for X in (A, C, B)]
        r = {"anh": ten, "mat": i, "fw": round(fw)}
        for nm, X in (("cu", lab[0]), ("moi", lab[1])):
            r["dE_" + nm] = round(float(np.median(np.linalg.norm(cv2.GaussianBlur(X, (0, 0), 2)[m] - cv2.GaussianBlur(lab[2], (0, 0), 2)[m], axis=1))), 2)
            r["dL_" + nm] = round(float(np.mean(X[..., 0][m] - lab[2][..., 0][m])), 2)
            for ci, cf in enumerate((1 / 300, 1 / 150, 1 / 80)):
                s = fw * cf
                band = lambda Y: (cv2.GaussianBlur(Y[..., 0], (0, 0), s) - cv2.GaussianBlur(Y[..., 0], (0, 0), 2.2 * s))[m]
                r[f"t{ci}_{nm}"] = round(float(np.std(band(X)) / np.std(band(lab[2]))), 3)
        tong.append(r); print(r, flush=True)
        if len(o) < 8 and fw > 160:
            x, y, w, h = [int(v) for v in f["box"]]
            cy, cx = y + int(h * 0.55), x + w // 2
            hh = min(360, int(fw * 0.5)); ww = int(hh * 1.2)
            sl = (slice(max(0, cy - hh // 2), max(0, cy - hh // 2) + hh), slice(max(0, cx - ww // 2), max(0, cx - ww // 2) + ww))
            rows = [cv2.resize(X[sl], (420, 360)) for X in (A, C, B)]
            for im, t in zip(rows, ("Loop chua lam da", "Loop DA MOI", "Evoto")):
                cv2.putText(im, t, (8, 24), 0, 0.7, (0, 0, 0), 3); cv2.putText(im, t, (8, 24), 0, 0.7, (255, 255, 255), 1)
            o.append(np.hstack(rows))
cv2.imwrite(GOC + "/kiem_tra_da_moi.jpg", np.vstack(o), [cv2.IMWRITE_JPEG_QUALITY, 92])
k = lambda n: np.array([t[n] for t in tong])
print("TRUNG VỊ", len(tong), "mặt:", {n: round(float(np.median(k(n))), 3) for n in tong[0] if n not in ("anh", "mat", "fw")})
