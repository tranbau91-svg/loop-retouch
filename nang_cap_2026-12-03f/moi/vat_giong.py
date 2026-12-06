#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""vat_giong.py – XOÁ THÔNG MINH nhớ vật cố định ở nền. [XOA-01]
Vật bạn tô xoá ở ảnh A (cây sắt, ổ điện, dây…) -> tìm đúng vật đó ở ảnh B:
  1. khớp NỀN hai ảnh (điểm đặc trưng ngoài người) -> vị trí dự đoán;
  2. dò quanh đó bằng chính hình của vật + viền quanh vật, rồi nắn nhỏ (ECC);
  3. kiểm: vùng còn thấy phải giống hệt vật cũ, nếu không thì KHÔNG xoá;
  4. chừa người đứng che phía trước.
Nét trả về dạng {"d":…, "r":…, "v": [đa giác…]} (toạ độ 0..1), tô chẵn lẻ nên có lỗ ở chỗ người đứng."""
import cv2
import numpy as np

CANH = 1600


def mau(img, nguoi):
    """Dữ liệu một ảnh: ảnh nhỏ cạnh dài 1600, mặt nạ người (nở nhẹ), điểm đặc trưng ngoài người."""
    s = CANH / max(img.shape[:2])
    n = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    H, W = n.shape[:2]
    ng = np.zeros((H, W), np.uint8)
    if nguoi is not None:
        ng = (cv2.resize(nguoi.astype(np.float32), (W, H)) > 0.3).astype(np.uint8) * 255
        ng = cv2.dilate(ng, np.ones((9, 9), np.uint8))
    g = cv2.cvtColor(n, cv2.COLOR_BGR2GRAY)
    k, d = cv2.SIFT_create(4000, contrastThreshold=0.02).detectAndCompute(g, cv2.bitwise_not(ng))
    lab = cv2.GaussianBlur(cv2.cvtColor(n, cv2.COLOR_BGR2LAB), (0, 0), 1)
    return {"g": g, "lab": lab, "ng": ng, "kp": np.float32([p.pt for p in k]), "ds": d, "co_ng": nguoi is not None}


def khop_nen(a, b):
    """Các cặp điểm nền khớp của hai ảnh + phép biến đổi chung, hoặc None."""
    if a["ds"] is None or b["ds"] is None or len(a["kp"]) < 20 or len(b["kp"]) < 20:
        return None
    m = [x for x, y in (z for z in cv2.FlannBasedMatcher({"algorithm": 1, "trees": 4}, {"checks": 48})
                        .knnMatch(a["ds"], b["ds"], k=2) if len(z) == 2) if x.distance < 0.75 * y.distance]
    if len(m) < 20:
        return None
    p, q = a["kp"][[x.queryIdx for x in m]], b["kp"][[x.trainIdx for x in m]]
    M, o = cv2.estimateAffinePartial2D(p, q, method=cv2.RANSAC, ransacReprojThreshold=12.0, maxIters=5000)
    if M is None or o.sum() < 18 or o.mean() < 0.2:
        return None
    tl = float(np.hypot(M[0, 0], M[1, 0]))
    if not 0.5 < tl < 2 or abs(np.degrees(np.arctan2(M[1, 0], M[0, 0]))) > 12:
        return None
    o = o[:, 0] > 0
    return M, p[o], q[o]


def _zncc(x, y, w):
    n = w.sum()
    if n < 30:
        return 0.0, 0.0
    x, y = x - (x * w).sum() / n, y - (y * w).sum() / n
    vx, vy = (x * x * w).sum() / n, (y * y * w).sum() / n
    return float((x * y * w).sum() / n / max(np.sqrt(vx * vy), 1e-6)), float(np.sqrt(min(vx, vy)))


def _mau_hop(A, B, dung, vat):
    """(khớp màu a/b −1..1, vùng có màu phân biệt không, độ khác của "vật so với nền quanh" giữa hai ảnh 0..)."""
    v, n = dung & vat, dung & ~vat
    if v.sum() < 30 or n.sum() < 30:
        return 0.0, False, 0.0
    w = dung.astype(np.float32)
    z1, t1 = _zncc(A[..., 1], B[..., 1], w)
    z2, t2 = _zncc(A[..., 2], B[..., 2], w)
    f = lambda M, o: np.median(M[o], 0)
    da, db = f(A, v) - f(A, n), f(B, v) - f(B, n)           # vật khác nền bao nhiêu: hai ảnh phải cùng hướng
    khac = float(np.linalg.norm(da - db) / max(np.linalg.norm(da), np.linalg.norm(db), 12.0))
    tong = t1 + t2
    return float((z1 * t1 + z2 * t2) / max(tong, 1e-3)), tong > 6, khac


def tim(a, b, mn, kh):
    """Vật cố định: giữa hai ảnh chỉ đổi vị trí / kích thước. Thử theo điểm khớp quanh vật, theo cả nền, rồi (chưa chắc)
    dò thêm vài cỡ lớn – nhỏ hơn – lấy kết quả điểm cao nhất."""
    tot = _tim(a, b, mn, kh, True)
    for quanh, co in ((False, 1.0), (False, 0.95), (False, 1.05), (True, 0.97), (True, 1.03)):
        if tot[1] >= 80:
            break
        k2 = _tim(a, b, mn, kh, quanh, co)
        if k2[1] > tot[1]:
            tot = k2
        if tot[1] < 10 and quanh is False and co == 1.0 and tot[0] is None and kh[1].shape[0] < 60:
            break
    return tot


def _tim(a, b, mn, kh, quanh, co=1.0):
    """Vật mn (mặt nạ uint8 cỡ a['g']) ở ảnh b. -> (mặt nạ ở b đã chừa người, điểm 0..100, lý do)."""
    M0, P, Q = kh
    ys, xs = np.nonzero(mn)
    if not len(xs):
        return None, 0, "nét nằm ngoài ảnh"
    Hb, Wb = b["g"].shape
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    if cv2.countNonZero(cv2.bitwise_and(mn, a["ng"])) > 0.5 * len(xs):
        return None, 0, "vật nằm trên người"
    M = M0
    c = np.float64([(x0 + x1) / 2, (y0 + y1) / 2])          # khớp riêng vùng quanh vật (gần – xa lệch khác nhau)
    kc = np.linalg.norm(P - c, axis=1)
    gan = kc < max(250, 0.8 * np.hypot(x1 - x0, y1 - y0))
    if quanh and gan.sum() >= 14:
        M2, o2 = cv2.estimateAffinePartial2D(P[gan], Q[gan], method=cv2.RANSAC, ransacReprojThreshold=4.0)
        if M2 is not None and o2.sum() >= 10 and 0.8 < np.hypot(M2[0, 0], M2[1, 0]) / np.hypot(M0[0, 0], M0[1, 0]) < 1.25:
            M = M2
    if co != 1.0:                                           # phóng / thu quanh tâm vật
        M = M.copy()
        tb = M[:, :2] @ c + M[:, 2]
        M[:, :2] *= co
        M[:, 2] = tb - M[:, :2] @ c
    pad = int(np.clip(0.35 * max(x1 - x0, y1 - y0), 24, 90))
    ex = np.float64([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) @ M[:, :2].T + M[:, 2]
    R = 88                                                   # dò thêm ±5 % cạnh dài (đứng lệch góc: vật gần – xa dời khác nhau)
    X0, Y0 = int(ex[:, 0].min()) - pad, int(ex[:, 1].min()) - pad
    X1, Y1 = int(ex[:, 0].max()) + pad + 1, int(ex[:, 1].max()) + pad + 1
    if X1 - X0 > 2.2 * Wb or Y1 - Y0 > 2.2 * Hb:
        return None, 0, "lệch quá"
    hop = min(X1 - pad, Wb) - max(X0 + pad, 0), min(Y1 - pad, Hb) - max(Y0 + pad, 0)
    if min(hop) < 4:
        return None, 0, "vật ra ngoài khung"
    w, h = X1 - X0, Y1 - Y0
    Mt = M.copy()
    Mt[:, 2] -= (X0, Y0)
    tA = lambda im, vien=0: cv2.warpAffine(im, Mt, (w, h), flags=cv2.INTER_LINEAR, borderValue=vien)
    T = tA(a["g"]).astype(np.float32)
    coA = tA(np.full_like(a["g"], 255)) > 250
    vat = tA(mn) > 127
    ngA = tA(a["ng"]) > 127
    vanh = cv2.dilate(vat.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * min(pad, 24) + 1,) * 2)) > 0
    dung = vanh & coA & ~ngA
    # vùng tìm ở b, phần ngoài ảnh và người không tính
    Lm = cv2.copyMakeBorder(b["lab"], R + max(0, -Y0), R + max(0, Y1 - Hb), R + max(0, -X0), R + max(0, X1 - Wb), cv2.BORDER_REPLICATE)
    L = cv2.copyMakeBorder(b["g"], R + max(0, -Y0), R + max(0, Y1 - Hb), R + max(0, -X0), R + max(0, X1 - Wb), cv2.BORDER_REPLICATE)
    Nb = cv2.copyMakeBorder(b["ng"], R + max(0, -Y0), R + max(0, Y1 - Hb), R + max(0, -X0), R + max(0, X1 - Wb),
                            cv2.BORDER_CONSTANT, value=255)
    ox, oy = X0 + max(0, -X0), Y0 + max(0, -Y0)
    S = L[oy:oy + h + 2 * R, ox:ox + w + 2 * R]
    Ns = Nb[oy:oy + h + 2 * R, ox:ox + w + 2 * R] > 127
    Sm = Lm[oy:oy + h + 2 * R, ox:ox + w + 2 * R].astype(np.float32) * (1, 1.5, 1.5)
    Tm = tA(a["lab"]).astype(np.float32) * (1, 1.5, 1.5)
    Sm, Tm = Sm.astype(np.float32), Tm.astype(np.float32)
    tot = None
    # thô (nửa cỡ): bỏ điểm bị người ở b che theo vị trí dự đoán
    moi = dung & ~Ns[R:R + h, R:R + w]
    if (moi & vat).sum() < 0.25 * vat.sum() or moi.sum() < 200:
        return None, 0, "bị người che / ra ngoài khung"
    k = 3
    tt = cv2.resize(Tm, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
    tw = cv2.resize(moi.astype(np.float32), (tt.shape[1], tt.shape[0]), interpolation=cv2.INTER_AREA)
    ss = cv2.resize(Sm, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA).astype(np.float32)
    if ss.shape[0] < tt.shape[0] or ss.shape[1] < tt.shape[1]:
        return None, 0, "vùng dò nhỏ"
    r = cv2.matchTemplate(ss, tt, cv2.TM_CCOEFF_NORMED, mask=cv2.merge([tw] * 3))
    r = np.where(np.isfinite(r) & (np.abs(r) <= 1.001), r, -1)
    yy, xx = np.mgrid[0:r.shape[0], 0:r.shape[1]]
    r2 = r - 0.002 * np.hypot(xx - R / k, yy - R / k)       # ngang nhau thì lấy chỗ gần dự đoán
    j = np.unravel_index(int(r2.argmax()), r.shape)
    dx, dy = j[1] * k - R, j[0] * k - R
    cua = np.float32([[1, 0, R + dx], [0, 1, R + dy]])
    g4 = np.float32([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]])
    cachs = [cua]
    for dau in (cua, np.float32([[1, 0, R], [0, 1, R]])):
        for nguon in (None, cv2.bitwise_not(Ns.astype(np.uint8) * 255)):   # nắn nhỏ; có / không bỏ phần người
            try:
                c2 = cv2.findTransformECC(T.astype(np.uint8), S, dau.copy(), cv2.MOTION_AFFINE,
                                          (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4), nguon, 3)[1]
                if np.abs(g4 @ c2.T - g4 @ dau.T).max() < 16:
                    cachs.append(c2)
            except cv2.error:
                pass
    for C in cachs:
        nguoc = lambda im, vien=0: cv2.warpAffine(im, C, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=vien)
        Sb = nguoc(S).astype(np.float32)
        nb = nguoc(Ns.astype(np.uint8) * 255, 255) > 100
        t2 = dung & ~nb
        z, _ = _zncc(T, Sb, t2.astype(np.float32))
        z += _mau_hop(Tm, nguoc(Sm), t2, vat)[0]
        if tot is None or z > tot[0]:
            tot = (z, C, Sb, nb, t2)
    _, C, Sb, nb, t2 = tot
    z_vung, _ = _zncc(T, Sb, t2.astype(np.float32))
    z_mau, co_mau, khac = _mau_hop(Tm, cv2.warpAffine(Sm, C, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP), t2, vat)
    thay = (vat & t2).sum() / max(1, vat.sum())
    if thay < 0.25:
        return None, 0, "bị người che"
    # trong lòng vật (nở 3 px): chính vật phải còn ở đó; viền vật là chỗ phân biệt được
    trong = cv2.dilate(vat.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    z_vat, tp = _zncc(cv2.GaussianBlur(T, (0, 0), 1), cv2.GaussianBlur(Sb, (0, 0), 1), (trong & t2).astype(np.float32))
    if tp < 4:                                               # vật trơn, không có nét để xác nhận -> tin viền quanh, khắt hơn
        diem = z_vung - 0.08
    else:
        diem = min(z_vat + 0.06, z_vung + 0.04)
    if co_mau:                                              # màu của vật so với nền quanh phải giống (cây trắng ≠ vải hồng)
        diem = min(diem, z_mau + 0.1)
    diem -= 0.6 * max(0.0, khac - 0.35)
    # từng mảnh của vật: mảnh nào nhìn khác hẳn (có thứ khác che) thì không xoá
    g = lambda q: cv2.GaussianBlur(q, (0, 0), 5)
    f = t2.astype(np.float32)
    n = g(f) + 1e-4
    ma, mb = g(T * f) / n, g(Sb * f) / n
    va, vb = g(T * T * f) / n - ma ** 2, g(Sb * Sb * f) / n - mb ** 2
    cc = (g(T * Sb * f) / n - ma * mb) / np.sqrt(np.maximum(va * vb, 1e-3))
    lech = (cc < 0.15) & (np.maximum(va, vb) > 60) | (np.abs((ma - mb) - np.median((ma - mb)[t2])) > 40)
    lech = cv2.morphologyEx(lech.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)) > 0
    ty_lech = (lech & vat & t2).sum() / max(1, (vat & t2).sum())
    diem -= 0.5 * max(0.0, ty_lech - 0.1)
    # chỉ chừa mảng khác LỚN (đồ vật khác che phía trước); đốm nhỏ là do lệch nét, chừa ra sẽ xoá lỗ chỗ
    so, nh, tk, _ = cv2.connectedComponentsWithStats((lech & vat & t2).astype(np.uint8))
    che = np.isin(nh, [q for q in range(1, so) if tk[q, 4] > max(60, 0.12 * vat.sum())])
    if (che & vat).sum() > 0.2 * vat.sum():                 # phải chừa nhiều -> xoá dở dang xấu: chỉ gợi ý
        diem = min(diem, 0.59)
    # vật chạm mép ảnh A (cây bị cắt ở mép): ở B có thể thấy dài thêm -> kéo dài tối đa 4 % ra ngoài mép
    Ha, Wa = mn.shape
    noi = cv2.copyMakeBorder(mn, 64, 64, 64, 64, cv2.BORDER_REPLICATE)
    noi[:64, :64] = noi[:64, -64:] = noi[-64:, :64] = noi[-64:, -64:] = 0
    Cn = np.vstack([C, [0, 0, 1]]) @ np.vstack([Mt, [0, 0, 1]]) @ np.float64([[1, 0, -64], [0, 1, -64], [0, 0, 1]])
    Cn = np.float64([[1, 0, X0 - R], [0, 1, Y0 - R], [0, 0, 1]]) @ Cn
    keo = cv2.warpAffine(noi, Cn[:2], (Wb, Hb), flags=cv2.INTER_LINEAR) > 100 if (x0 < 3 or y0 < 3 or x1 > Wa - 3 or y1 > Ha - 3) else None
    giu = cv2.dilate(vat.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))) > 0   # nới viền: nét tô hay sát vật
    giu &= ~nb & ~(cv2.dilate(che.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
    Cd = C.copy()
    Cd[:, 2] += (X0 - R, Y0 - R)
    kq = cv2.warpAffine(giu.astype(np.uint8) * 255, Cd, (Wb, Hb), flags=cv2.INTER_LINEAR)
    kq = kq > 100
    if keo is not None:
        goc = cv2.warpAffine(noi * 0, Cn[:2], (Wb, Hb), borderValue=255) > 100          # ngoài tầm kéo dài
        trong_a = cv2.warpAffine(np.full_like(mn, 255), (Cn @ np.float64([[1, 0, 64], [0, 1, 64], [0, 0, 1]]))[:2], (Wb, Hb)) > 100
        kq |= keo & ~trong_a & ~goc
    kq = (kq & (b["ng"] == 0)).astype(np.uint8) * 255
    return (kq if cv2.countNonZero(kq) >= 20 else None), int(round(100 * max(0.0, diem))), f"vùng {z_vung:.2f} vật {z_vat:.2f} màu {z_mau:.2f} khác {khac:.2f} thấy {thay:.2f} lệch {ty_lech:.2f}"


def da_giac(m):
    """Mặt nạ uint8 -> các nét đa giác (mỗi mảng liền một nét, gồm cả lỗ)."""
    H, W = m.shape
    cs, hc = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    kq = []
    for i, c in enumerate(cs):
        if hc[0][i][3] >= 0 or cv2.contourArea(c) < 6:
            continue
        v, j = [c], hc[0][i][2]
        while j >= 0:
            if cv2.contourArea(cs[j]) >= 6:
                v.append(cs[j])
            j = hc[0][j][0]
        v = [cv2.approxPolyDP(x, 0.8, True)[:, 0] for x in v]
        v = [[[round((float(x) + .5) / W, 5), round((float(y) + .5) / H, 5)] for x, y in q] for q in v if len(q) >= 3]
        if v:
            kq.append({"d": [v[0][0]], "r": 0.001, "v": v})
    return kq
