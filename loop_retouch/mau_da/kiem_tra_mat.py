"""Kiểm tra phần mắt / mày / môi / tóc mới trên 10 ảnh GIỮ RIÊNG: tỉ lệ độ nét (so Evoto = 1) ở 3 tầng trong vùng
quanh mắt, mày, môi, tóc; lòng trắng / tròng ΔL so Evoto; tờ so sánh vùng mắt phóng to."""
import json, os, sys, pickle
GOC = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(GOC))
import cv2, numpy as np, da_moi
KT = [os.path.splitext(r["ten"])[0] for r in json.load(open(GOC + "/chon_50.json")) if r["kiem_tra"]]
g = lambda x, s: cv2.GaussianBlur(x, (0, 0), max(0.5, s))
VUNG = {"mat": (4, 5), "may": (2, 3), "moi": (12, 13), "toc": (17,)}
kq = {"cu": {}, "moi": {}}; o = []
for ten in KT:
    z = np.load(f"{GOC}/cap2/{ten}.npz"); mats = pickle.loads(z["mats"].tobytes())
    A = cv2.imread(f"{GOC}/cap2/{ten}.mau.jpg"); B = cv2.imread(f"{GOC}/cap2/{ten}.ev.jpg")
    C = da_moi.ap(A, mats, {"da_moi": 100})
    for f in mats:
        fw = f["box"][2]
        if fw < 110 or f.get("fp") is None: continue
        x0, y0, x1, y1, n = f["fp"]; n = cv2.resize(n, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        lab = [cv2.cvtColor(X[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB) for X in (A, C, B)]
        for v, lbl in VUNG.items():
            m = np.isin(n, lbl)
            if v == "mat": m = cv2.dilate(m.astype(np.uint8), np.ones((max(3, int(fw / 25)),) * 2, np.uint8)).astype(bool)
            if m.sum() < 150: continue
            for ci, cf in enumerate((1 / 300, 1 / 100, 1 / 40)):
                s = fw * cf; bd = lambda X: (g(X[..., 0], s) - g(X[..., 0], 2.2 * s))[m]
                for nm, X in (("cu", lab[0]), ("moi", lab[1])):
                    kq[nm].setdefault(f"{v}{ci}", []).append(np.std(bd(X)) / max(np.std(bd(lab[2])), 1e-6))
        em = cv2.erode(np.isin(n, (4, 5)).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        if em.sum() > 30:
            v = lab[0][..., 0][em]; p25, p75 = np.percentile(v, [30, 75])
            for nm, X in (("cu", lab[0]), ("moi", lab[1])):
                kq[nm].setdefault("trang_dL", []).append(np.mean(X[..., 0][em & (lab[0][..., 0] >= p75)] - lab[2][..., 0][em & (lab[0][..., 0] >= p75)]))
                kq[nm].setdefault("trong_dL", []).append(np.mean(X[..., 0][em & (lab[0][..., 0] <= p25)] - lab[2][..., 0][em & (lab[0][..., 0] <= p25)]))
        if len(o) < 8 and fw > 150 and f.get("lm") is not None:
            lm = np.asarray(f["lm"])[:, :2]; cx, cy = lm[[33, 263]].mean(0); w = int(fw * 0.9); hh = int(w * 0.38)
            sl = (slice(max(0, int(cy - hh / 2)), int(cy + hh / 2)), slice(max(0, int(cx - w / 2)), int(cx + w / 2)))
            if A[sl].size == 0 or A[sl].shape[0] < 10 or A[sl].shape[1] < 10: continue
            r = [cv2.resize(X[sl], (520, int(520 * hh / w))) for X in (A, C, B)]
            for im, t in zip(r, ("Loop truoc", "Loop MOI", "Evoto")): cv2.putText(im, t, (6, 20), 0, 0.6, (255, 255, 255), 2)
            o.append(np.hstack(r))
for nm in ("cu", "moi"):
    print(nm, {k: round(float(np.median(v)), 3) for k, v in kq[nm].items()})
cv2.imwrite(GOC + "/kiem_tra_mat.jpg", np.vstack(o), [cv2.IMWRITE_JPEG_QUALITY, 92])
