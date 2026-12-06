#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cat_giong.py – TAB CẮT & XOAY thông minh: [PHN-02]
  1. nghieng(): độ nghiêng của ảnh = góc máy ghi trong ảnh (Panasonic: thẻ RollAngle 0x0090) tinh chỉnh bằng các đường
     DỌC trong ảnh (có tính máy ngửa / chúc: đường dọc xoè đều hai bên). Đo 03/12 (477 ảnh đều có góc máy; 53 ảnh nhiều
     đường dọc): góc máy lệch đường dọc trung vị 0,6°; cách cũ ca.do_nghieng hay bắt nhầm cạnh bàn / tường chéo (3–5°).
  2. giong(): ảnh kế chụp gần giống ảnh vừa cắt -> đưa KHUNG CẮT + góc xoay của ảnh đó sang, dời theo chỗ người đứng."""
import struct

import cv2
import numpy as np

LECH_TOI_DA = 8.0           # máy nghiêng hơn mức này = cố ý chụp nghiêng -> không tự thẳng


# ---------------------------------------------------------------- 1. độ nghiêng
def _ifd(d, o, b, e):
    r = {}
    for i in range(struct.unpack_from(e + "H", d, b + o)[0]):
        p = b + o + 2 + 12 * i
        t, _, c, v = struct.unpack_from(e + "HHII", d, p)
        r[t] = (c, v, p + 8)
    return r


def goc_may(duong):
    """(góc nghiêng máy đã bù chiều ảnh: + = máy xoay theo kim đồng hồ, độ ngửa) hoặc None nếu ảnh RAW không ghi."""
    try:
        with open(duong, "rb") as fh:
            d = fh.read(6_000_000)
        if d[:4] != b"IIU\x00":                            # chỉ tin RAW: ảnh JPG có thể đã xoay bằng phần mềm khác
            return None
        goc = _ifd(d, struct.unpack_from("<I", d, 4)[0], 0, "<")
        j = goc[0x2e][1] if 0x2e in goc else d.find(b"\xff\xd8\xff\xe1")
        k = d.find(b"Exif\0\0", j, j + 65000)
        if j < 0 or k < 0:
            return None
        b = k + 6
        e = "<" if d[b:b + 2] == b"II" else ">"
        r = _ifd(d, struct.unpack_from(e + "I", d, b + 4)[0], b, e)
        x = _ifd(d, r[0x8769][1], b, e)
        m = x[0x927c][1]
        if d[b + m:b + m + 9] != b"Panasonic":
            return None
        mk = _ifd(d, m + 12, b, e)
        so = lambda t: struct.unpack_from(e + "h", d, mk[t][2])[0] / 10
        chieu = struct.unpack_from(e + "H", d, r[0x112][2])[0] if 0x112 in r else 1
        goc_ = so(0x90) + {1: 0, 8: 90, 6: -90, 3: 180}.get(chieu, 0)
        return (goc_ + 180) % 360 - 180, so(0x91)
    except (OSError, KeyError, struct.error, IndexError):
        return None


def _duong_doc(img):
    """Các đoạn thẳng gần dọc: (vị trí ngang −1..1, độ nghiêng độ [+ = như ca.do_nghieng], chiều dài)."""
    s = min(1.0, 1600 / max(img.shape[:2]))
    g = cv2.cvtColor(cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img, cv2.COLOR_BGR2GRAY)
    l = cv2.createLineSegmentDetector().detect(g)[0]
    if l is None:
        return None
    l = l[:, 0]
    dx, dy = l[:, 2] - l[:, 0], l[:, 3] - l[:, 1]
    L = np.hypot(dx, dy)
    a = -np.degrees(np.arctan2(dx * np.where(dy < 0, -1, 1), np.abs(dy)))
    v = (L > 0.05 * max(g.shape)) & (np.abs(a) < 12)
    W = g.shape[1]
    return ((l[v, 0] + l[v, 2]) / 2 - W / 2) / (W / 2), a[v], L[v]


def _doc(dg, giua, rong, bs):
    """Tìm độ nghiêng a (đường dọc ở x nghiêng a − b·x: máy ngửa thì xoè) trong giua ± rong. -> (a, tỉ lệ dài, số đoạn)."""
    X, A, w = dg
    bins = np.arange(giua - rong, giua + rong + 0.13, 0.25)
    tot = None
    for b in bs:
        h = np.convolve(np.histogram(A + b * X, bins, weights=w)[0], [.5, 1, 1, .5], "same")
        k = int(h.argmax())
        d = h[k] / w.sum() - 0.01 * abs(b)
        if tot is None or d > tot[0]:
            tot = (d, b, bins[k] + 0.125)
    r = A + tot[1] * X
    o = np.abs(r - tot[2]) < 0.7
    return (float(np.average(r[o], weights=w[o])), float(w[o].sum() / w.sum()), int(o.sum())) if o.sum() >= 5 else None


def nghieng(img, duong=None):
    """-> (độ nghiêng của ảnh, cùng dấu ca.do_nghieng – xoay −giá trị này là thẳng; nguồn). 0 nếu không chắc / cố ý nghiêng."""
    may = goc_may(duong) if duong else None
    dg = _duong_doc(img)
    if may is not None:
        a = -may[0]
        if abs(a) > LECH_TOI_DA:
            return 0.0, "máy nghiêng nhiều (cố ý) – giữ nguyên"
        if dg is not None and len(dg[1]) >= 8:
            b0 = -0.55 * float(np.clip(may[1], -15, 15))    # máy ngửa / chúc -> đường dọc xoè
            k = _doc(dg, a, 1.6, np.linspace(b0 - 3, b0 + 3, 13))
            if k is not None and k[1] > 0.45 and k[2] >= 10 and abs(k[0] - a) <= 1.5:
                return k[0], "góc máy + đường dọc"
        # chỉ có góc máy (sai số ~0,4–1°): lệch ít thì để yên, lệch nhiều mà không có đường dọc xác nhận thì không dám xoay
        return (a, "góc máy") if 0.8 <= abs(a) <= 5 else (0.0, "góc máy " + ("gần thẳng" if abs(a) < 0.8 else "không chắc – giữ nguyên"))
    if dg is not None and len(dg[1]) >= 12:
        k = _doc(dg, 0.0, 6.0, np.linspace(-8, 8, 33))
        if k is not None and k[1] > 0.6 and k[2] >= 15:
            return k[0], "đường dọc trong ảnh"
    return 0.0, "không đủ đường dọc"


# ---------------------------------------------------------------- 2. giống ảnh vừa cắt
CANH = 900


def mau(img, mats, duong=None):
    """Dữ liệu nhỏ của một ảnh để so: điểm đặc trưng (cạnh dài 900), mặt 0..CANH."""
    s = CANH / max(img.shape[:2])
    n = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    k, d = cv2.SIFT_create(1500).detectAndCompute(cv2.cvtColor(n, cv2.COLOR_BGR2GRAY), None)
    return {"hw": n.shape[:2], "kp": np.float32([p.pt for p in k]), "ds": d,
            "mat": [np.float32(m["box"]) * (CANH / max(img.shape[:2])) for m in mats or []]}


def giong(a, b):
    """Ảnh b có gần giống ảnh a không. -> {"giong": 0..100, "M": 2x3 (toạ độ a -> b, cỡ 900), "goc": b xoay thêm (độ)} hoặc None."""
    if a["hw"][0] > a["hw"][1] and b["hw"][0] < b["hw"][1] or a["hw"][0] < a["hw"][1] and b["hw"][0] > b["hw"][1]:
        return None
    M, tin = None, 0.0
    if a["ds"] is not None and b["ds"] is not None and len(a["kp"]) >= 30 and len(b["kp"]) >= 30:
        m = [x for x, y in (z for z in cv2.BFMatcher().knnMatch(a["ds"], b["ds"], k=2) if len(z) == 2)
             if x.distance < 0.75 * y.distance]
        if len(m) >= 25:
            p = a["kp"][[x.queryIdx for x in m]]
            q = b["kp"][[x.trainIdx for x in m]]
            M, o = cv2.estimateAffinePartial2D(p, q, method=cv2.RANSAC, ransacReprojThreshold=5.0)
            if M is not None:
                n = int(o.sum())
                tl, goc = float(np.hypot(M[0, 0], M[1, 0])), float(np.degrees(np.arctan2(M[1, 0], M[0, 0])))
                tin = n / len(m)
                if n < 25 or tin < 0.3 or not 0.7 < tl < 1.4 or abs(goc) > 6:
                    M = None
                else:
                    tin = min(1.0, 0.35 + 0.65 * min(1.0, n / 150)) * min(1.0, 0.5 + tin)
    ma, mb = a["mat"], b["mat"]
    lech, cap = np.zeros(2), 0
    if M is not None and ma and mb:                        # người dời chỗ so với nền -> khung dời theo mặt
        dd = []
        tam = lambda f: np.float64([f[0] + f[2] / 2, f[1] + f[3] / 2])
        con = list(range(len(mb)))
        for f in sorted(ma, key=lambda f: -f[2] * f[3])[:6]:
            c = M[:, :2] @ tam(f) + M[:, 2]
            g = [(np.linalg.norm(tam(mb[j]) - c), j) for j in con if 0.6 < mb[j][2] / max(f[2], 1) < 1.6]
            if g and min(g)[0] < 2.2 * f[2]:
                j = min(g)[1]
                con.remove(j)
                dd.append((tam(mb[j]) - c, float(f[2] * f[3])))
        cap = len(dd)
        if dd:
            w = np.float64([x[1] for x in dd])
            lech = (np.float64([x[0] for x in dd]) * w[:, None]).sum(0) / w.sum()
            tin *= 0.6 + 0.4 * cap / min(6, len(ma))
        else:
            tin *= 0.5
    if M is None:
        return None
    return {"giong": int(round(100 * tin)), "M": M, "lech": lech, "goc": float(np.degrees(np.arctan2(M[1, 0], M[0, 0]))),
            "cap": cap}


def _bd(p, W, H, bien_doi):
    f, M, k = bien_doi(p, W, H)
    return f, (float(np.hypot(M[0, 0], M[1, 0])) if M is not None else 1.0), k


def khung_giong(a, b, kq, ts, bien_doi, xoay=None):
    """Khung cắt + xoay của ảnh a (ts) -> thông số cho ảnh b. Trả dict các khoá cat_* / xoay… hoặc None."""
    p = dict(ts)
    (Ha, Wa), (Hb, Wb) = a["hw"], b["hw"]
    moi = {k: ts[k] for k in ("cat_tl", "cat_rong", "cat_cao", "cat_bc", "cat_xoan", "xoay90", "lat_ngang", "lat_doc",
                              "phong", "dich_ngang", "dich_doc") if k in ts}
    xo = float(ts.get("xoay", 0) or 0)
    # ảnh b nghiêng thêm goc so với ảnh a -> xoay bù để thẳng y như a (lệch nhỏ hơn 0,3° bỏ qua)
    moi["xoay"] = round(float(np.clip(xo - (kq["goc"] if abs(kq["goc"]) >= 0.3 else 0.0), -45, 45)), 1)
    if xoay is not None:
        moi["xoay"] = xoay
    w, h = float(p.get("cat_w", 0) or 0), float(p.get("cat_h", 0) or 0)
    if not (w > 0 and h > 0):
        return dict(moi, cat_x=0, cat_y=0, cat_w=0, cat_h=0)
    fa, za, ka = _bd(p, Wa, Ha, bien_doi)
    fb, zb, kb = _bd(dict(p, **moi), Wb, Hb, bien_doi)
    xoay_khung = lambda W, H, k: (H, W) if k % 2 else (W, H)
    Wa2, Ha2 = xoay_khung(Wa, Ha, ka)
    Wb2, Hb2 = xoay_khung(Wb, Hb, kb)
    # tâm khung trong ảnh a (giải ngược phép biến đổi tuyến tính)
    c = np.float64([(float(p["cat_x"]) + w / 2) * Wa2, (float(p["cat_y"]) + h / 2) * Ha2])
    o, ex, ey = (np.float64(fa(*v)) for v in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))
    g = np.linalg.solve(np.column_stack([ex - o, ey - o]), c - o)
    q = kq["M"][:, :2] @ g + kq["M"][:, 2] + kq["lech"]
    c2 = np.float64(fb(*q))
    s = float(np.hypot(kq["M"][0, 0], kq["M"][1, 0])) * zb / za
    cw, ch = w * Wa2 * s, h * Ha2 * s
    k = min(1.0, Wb2 / cw, Hb2 / ch)
    cw, ch = cw * k, ch * k
    x = float(np.clip(c2[0] - cw / 2, 0, Wb2 - cw))
    y = float(np.clip(c2[1] - ch / 2, 0, Hb2 - ch))
    # mặt đang nằm gần trọn trong khung mà bị mép cắt ngang -> dời khung vừa đủ (nếu khung chứa nổi)
    hop = []
    for f in b["mat"]:
        xs, ys = fb(np.float64([f[0], f[0] + f[2]] * 2), np.float64([f[1], f[1], f[1] + f[3], f[1] + f[3]]))
        fx0, fx1, fy0, fy1 = xs.min(), xs.max(), ys.min() - 0.35 * f[3], ys.max()
        t = max(0, min(fx1, x + cw) - max(fx0, x)) * max(0, min(fy1, y + ch) - max(fy0, y)) / max(1, (fx1 - fx0) * (fy1 - fy0))
        if t > 0.5:
            hop.append((fx0, fy0, fx1, fy1))
    if hop:
        hx0, hy0, hx1, hy1 = min(v[0] for v in hop), min(v[1] for v in hop), max(v[2] for v in hop), max(v[3] for v in hop)
        if hx1 - hx0 < cw:
            x = float(np.clip(min(max(x, hx1 - cw), hx0), 0, Wb2 - cw))
        if hy1 - hy0 < ch:
            y = float(np.clip(min(max(y, hy1 - ch), hy0), 0, Hb2 - ch))
    moi.update(cat_x=round(x / Wb2, 4), cat_y=round(y / Hb2, 4), cat_w=round(cw / Wb2, 4), cat_h=round(ch / Hb2, 4))
    return moi
