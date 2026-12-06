#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kieu_cat.py – học KIỂU CẮT của bạn từ các ảnh đã cắt tay rồi đoán khung cho ảnh chưa cắt. [CAT-03]
Đo 03/12 trên 21 ảnh TT 26.11 (bỏ từng ảnh ra rồi đoán): dọc / ngang đúng 20/21 (theo số người); khung trùng 0,94 (dọc),
0,93 (ngang) so với 0,79 / 0,87 của khung mặc định. Đã thử và kém hơn: bù độ lệch tâm trung vị (0,92), chỉ lấy tâm vùng người."""
import numpy as np

SO_MAU, IT_NHAT, KHAC_CANH = 5, 3, 0.22


def dac_trung(mat, nguoi):
    """mat: [[x0,y0,x1,y1]] 0..1, nguoi: mặt nạ người uint8 (ảnh đã xoay). -> số đo nhóm người chính, None nếu không có mặt."""
    import cv2
    if not len(mat):
        return None
    F = np.float64(mat)
    H, W = nguoi.shape
    n, nh, st, _ = cv2.connectedComponentsWithStats((nguoi > 0).astype(np.uint8))
    C = []
    for i in range(1, n):
        if st[i, 4] < 0.004 * W * H:
            continue
        c = [st[i, 0] / W, st[i, 1] / H, (st[i, 0] + st[i, 2]) / W, (st[i, 1] + st[i, 3]) / H]
        if any(c[0] - .02 <= (f[0] + f[2]) / 2 <= c[2] + .02 and c[1] - .05 <= (f[1] + f[3]) / 2 <= c[3] for f in F):
            C.append(c)
    C = np.float64(C) if C else F
    x0, t, x1, b = C[:, 0].min(), C[:, 1].min(), C[:, 2].max(), C[:, 3].max()
    return {"x0": x0, "x1": x1, "t": t, "b": b, "cx": (x0 + x1) / 2, "fx": float(((F[:, 0] + F[:, 2]) / 2).mean()),
            "fx0": float(F[:, 0].min()), "fx1": float(F[:, 2].max()), "ft": float(F[:, 1].min()), "n": len(F),
            "fh": float(np.median(F[:, 3] - F[:, 1])), "doc_goc": H > W, "A": W / H}


def _doc(m):
    return m["k"][2] * m["f"]["A"] / m["k"][3] < 0.95


def nguong(mau):
    """Từ mấy người trở lên thì bạn cắt ngang (học từ ảnh ngang); None: bạn chỉ cắt một hướng."""
    d = [(m["f"]["n"], _doc(m)) for m in mau]
    if not d or len({q for _, q in d}) < 2:
        return None, 1.0
    diem = [(sum((n <= t) == q for n, q in d), -abs(t - 2), t) for t in range(0, 9)]
    dung, _, t = max(diem)
    return t, dung / len(d)


def doan(f, mau):
    """Khung đoán cho ảnh có số đo f. mau: [{k: khung 0..1, f, tl: {cat_tl, cat_rong, cat_cao}, ten}] (mới trước)."""
    mau = [m for m in mau if m["f"]["doc_goc"] == f["doc_goc"]]
    if len(mau) < IT_NHAT:
        return None
    xem = []
    t, tin = nguong(mau)
    doc = (f["n"] <= t) if t is not None else _doc(mau[0])
    if t is not None and tin < 0.75:
        xem.append("dọc / ngang chưa chắc")
    G = [m for m in mau if _doc(m) == doc]
    if len(G) < 2:                                          # hướng này bạn mới cắt 0–1 ảnh: chưa dám đoán
        return None
    xa = lambda m: abs(np.log(m["f"]["fh"] / f["fh"])) + .5 * abs(m["f"]["t"] - f["t"]) + .5 * abs(m["f"]["b"] - f["b"])
    G = sorted(G, key=xa)[:SO_MAU]
    if xa(G[0]) > KHAC_CANH:                                 # cảnh khác hẳn (cùng cảnh 0–0,14; ảnh đời thường 0,27–0,85): bạn tự cắt
        return None
    tv = lambda q: float(np.median(q))
    tam = lambda z: 0.5 * z["cx"] + 0.5 * z["fx"]
    ti = tv([m["k"][2] * m["f"]["A"] / m["k"][3] for m in G])     # tỉ lệ thật
    h = min(1.0, tv([m["k"][3] for m in G]))
    day = min(1.0, tv([m["k"][1] + m["k"][3] for m in G]))
    if doc or f["doc_goc"]:
        c = tam(f) if doc and not f["doc_goc"] else tv([m["k"][0] + m["k"][2] / 2 for m in G])
    else:
        c = tv([m["k"][0] + m["k"][2] / 2 for m in G])
    tran = f["t"] - 0.35 * f["fh"]                           # không cắt vào đầu
    if day - h > tran:
        h = min(1.0, day - max(0.0, tran))
    w = h * ti / f["A"]
    if w > 1:
        w, h = 1.0, f["A"] / ti
    x = min(max(0.0, c - w / 2), 1 - w)
    y = min(max(0.0, day - h), 1 - h)
    if f["fx0"] < x + 0.25 * f["fh"] / f["A"] or f["fx1"] > x + w - 0.25 * f["fh"] / f["A"]:
        xem.append("có người sát mép")
    elif f["x0"] < x - 0.02 or f["x1"] > x + w + 0.02:
        xem.append("tay / váy chạm mép")
    tl = G[0]["tl"]
    return {"khung": [round(float(v), 5) for v in (x, y, w, h)], "tl": tl, "doc": bool(doc), "xem": xem, "mau": [m["ten"] for m in G[:2]]}
