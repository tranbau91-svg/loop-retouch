#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chan_dung_hoc.py – HỌC CHÂN DUNG TỪNG ẢNH TỪ EVOTO (như học màu).

Mỗi ảnh: so ảnh Loop dựng từ RAW (đã có màu học, CHƯA làm chân dung) với BẢN XEM TRƯỚC của Evoto (đã bật Chỉnh sửa
chân dung, 2048 px) – màu đã khớp (ΔE ~1), nên phần còn khác chính là việc Evoto làm với NGƯỜI trong ảnh đó:
  0. CĂN KHUNG: điểm đặc trưng SIFT trên cả ảnh, mô hình co giãn đều + xoay + dịch (khung Evoto có thể lệch vài px /
     bị cắt mất một dải / khác cỡ). Khung không khớp ảnh gốc -> báo lỗi, không học bừa.
  1. TRƯỜNG BÓP HÌNH (dòng quang học): thon mặt, mũi / miệng nhỏ, mắt, hàm… quanh người (chi tiết) VÀ cả các dải Evoto
     kéo giãn trên toàn ảnh (chân dài / người cao kéo cả nền: đo P1441647 −13…−19 px ở dải dưới) – đúng từng ảnh.
     Kiểm chứng với ảnh Evoto xuất đủ độ phân giải: tương quan 0,96–0,98, sai lệch trung vị ~0,3 px (ảnh 2200 px).
  2. BẢN ĐỒ SÁNG TỐI CHÂN DUNG (sau khi bù bóp hình, tầng thấp, CHỈ trong người): da, cổ, mũi, mắt, môi, răng, tóc… –
     khớp ảnh xuất theo từng vùng (cổ +7,96 / +8,01; răng, môi, mắt tương quan 0,97–0,99).
  Bỏ chỗ có chữ logo "Evoto". Vân da nhỏ / độ nét bản xem trước không có -> vẫn do Da mới lo (phần tông của Da mới tự
  tắt khi ảnh có dữ liệu này, tránh cộng hai lần).
Lưu: CAI SAN/_hoc_anh/ev_<khoá ảnh>.chan_dung.npz – lưới cạnh dài LUOI, khung bao phần có thay đổi, số nguyên 16 / 8 bit;
khung Evoto đã chụp: ev_<khoá ảnh>.chan_dung.evoto.jpg (học lại không cần Evoto).
Áp: sau mọi bước da / mặt / dáng, trước cắt xoay – bóp hình rồi cộng bản đồ sáng tối (toạ độ tương đối, mọi cỡ ảnh).
"""
import hashlib
import json
import os
import threading

import cv2
import numpy as np

LUOI = 1100                 # cạnh dài lưới lưu (bản đồ đã làm mượt nên đủ cho ảnh 6000 px)
BUOC_G = 1 / 16.0           # đơn vị lưu dịch chuyển: 1/16 điểm ảnh của lưới
BUOC_T = 0.25               # đơn vị lưu sáng tối / màu: 0,25 L*a*b*
THANH = [("cd_dang", "Bóp hình theo Evoto (mặt, mũi, miệng, dáng người)", 0, 150, 100),
         ("cd_tong", "Sáng tối chân dung theo Evoto (da, cổ, mắt, răng, môi, tóc)", 0, 150, 100)]
_BD = {}
THONG_KE = {}               # lần dựng gần nhất: bat, da_ap, ly_do (giao diện hiện dấu "đã áp đủ")


def dau_anh(img):
    """Dấu vân ảnh 48×32 (xám, chuẩn hoá) – để không áp dữ liệu học của ảnh này lên ảnh khác (đồng bộ / cài sẵn
    chép nhầm 'cd_tep')."""
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (48, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    g = (g - g.mean()) / (g.std() + 1e-3)
    return g.astype(np.float16)


def khop_anh(du, img, nguong=0.85):
    d = du.get("dau")
    if d is None:
        return True
    a, b = d.astype(np.float32).ravel(), dau_anh(img).astype(np.float32).ravel()
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6)) >= nguong


def _xam_chuan(x):
    """Độ sáng chuẩn hoá cục bộ: bỏ chênh sáng / màu giữa hai bản để dòng quang học chỉ bám HÌNH."""
    g = cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32)
    m = cv2.GaussianBlur(g, (0, 0), 12)
    s = np.sqrt(cv2.GaussianBlur((g - m) ** 2, (0, 0), 12)) + 4
    return np.clip(128 + 40 * (g - m) / s, 0, 255).astype(np.uint8)


def _dis():
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    d.setFinestScale(0)
    d.setVariationalRefinementIterations(8)
    return d


def _mo_chuan(x, w, s):
    """Làm mượt có trọng số (normalized convolution)."""
    if x.ndim == 3:
        num = cv2.GaussianBlur(x * w[..., None], (0, 0), s)
    else:
        num = cv2.GaussianBlur(x * w, (0, 0), s)
    den = cv2.GaussianBlur(w, (0, 0), s) + 1e-4
    return num / (den[..., None] if x.ndim == 3 else den)


def can_toan_canh(L, B, nen):
    """Phối cảnh đưa B về khung L, chỉ dựa vào NỀN (không phải người) để không nuốt mất phần Evoto bóp hình.
    Trả (B đã căn, ma trận, ổn?). Không căn được / quá lệch -> giữ nguyên (hai bản vốn cùng khung)."""
    M = np.eye(3, dtype=np.float32)
    if nen is None or nen.mean() < 0.08:
        return B, M, False
    try:
        a, b = _xam_chuan(L).astype(np.float32), _xam_chuan(B).astype(np.float32)
        _, M = cv2.findTransformECC(a, b, M, cv2.MOTION_HOMOGRAPHY, (3, 300, 1e-7), nen.astype(np.uint8), 5)
    except cv2.error:
        return B, np.eye(3, dtype=np.float32), False
    H, W = L.shape[:2]
    goc = np.float32([[0, 0], [W, 0], [W, H], [0, H]]).reshape(-1, 1, 2)
    lech = np.abs(cv2.perspectiveTransform(goc, M) - goc).max()
    if lech > 0.04 * max(H, W):
        return B, np.eye(3, dtype=np.float32), False
    return cv2.warpPerspective(B, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                               borderMode=cv2.BORDER_REFLECT), M, True


_SIFT = {}                  # [EVO-05] điểm đặc trưng của vài ảnh xám vừa dùng (cùng khung Evoto được căn nhiều lần)
_SIFT_KHOA = threading.Lock()


def _diem_sift(x):
    k = (x.shape, hashlib.sha1(x.tobytes()).digest())
    with _SIFT_KHOA:
        if k in _SIFT:
            return _SIFT[k]
    v = cv2.SIFT_create(6000).detectAndCompute(x, None)
    with _SIFT_KHOA:
        _SIFT[k] = v
        while len(_SIFT) > 6:
            _SIFT.pop(next(iter(_SIFT)))
    return v


def can_dac_trung(L, B):
    """Phép đổi khung M (toạ độ L -> toạ độ B, 3×3) bằng điểm đặc trưng SIFT trên CẢ ẢNH, mô hình CO GIÃN ĐỀU + XOAY +
    DỊCH (khung Evoto và Loop chỉ khác nhau vậy). Không dùng phép chiếu 8 bậc / chỉ nền: Evoto kéo chân dài giãn CẢ DẢI
    NGANG dưới ảnh (nền lẫn người, đo P1441647: −13…−19 px) nên "nền tĩnh" là sai – phép chiếu tự do khớp nhầm vào dải đó
    (đo 03/12: tỉ lệ 0,94 thay vì 1,0005). Đa số điểm (phần ảnh Evoto không bóp) quyết định khung -> RANSAC ngưỡng chặt.
    Chịu được khung Evoto bị cắt mất một dải / lệch / khác tỉ lệ. Trả (M, số điểm khớp, tỉ lệ khớp, sai số trung vị px L)
    hoặc (None, 0, 0, None)."""
    CANH = 1600
    sL, sB = min(1.0, CANH / max(L.shape[:2])), min(1.0, CANH / max(B.shape[:2]))
    xam = lambda X, s: cv2.resize(cv2.cvtColor(X, cv2.COLOR_BGR2GRAY), None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    kL, dL = _diem_sift(xam(L, sL))
    kB, dB = _diem_sift(xam(B, sB))
    if dL is None or dB is None or len(kL) < 20 or len(kB) < 20:
        return None, 0, 0.0, None
    m = [a for a, b in (x for x in cv2.BFMatcher().knnMatch(dL, dB, k=2) if len(x) == 2) if a.distance < 0.75 * b.distance]
    if len(m) < 25:
        return None, 0, 0.0, None
    pL = np.float32([kL[a.queryIdx].pt for a in m]) / sL
    pB = np.float32([kB[a.trainIdx].pt for a in m]) / sB
    A, inl = cv2.estimateAffinePartial2D(pL, pB, method=cv2.RANSAC, ransacReprojThreshold=1.5 / sL, maxIters=5000,
                                         confidence=0.999)
    if A is None or int(inl.sum()) < 20:
        return None, 0, 0.0, None
    inl = inl.ravel().astype(bool)
    sai = np.linalg.norm(pL[inl] @ A[:, :2].T + A[:, 2] - pB[inl], axis=1)
    return np.vstack([A, [0, 0, 1]]).astype(np.float32), int(inl.sum()), float(inl.mean()), float(np.median(sai))


def _hop_trong(ok):
    """Hình chữ nhật trong cùng gần như không còn điểm ngoài khung (cắt dần mép nào còn nhiều điểm ngoài khung nhất)."""
    H, W = ok.shape
    x0, y0, x1, y1 = 0, 0, W, H                            # cắt dần mép nào còn nhiều điểm ngoài khung nhất
    while x1 - x0 > W * 0.6 and y1 - y0 > H * 0.6:
        t = [1 - ok[y0, x0:x1].mean(), 1 - ok[y1 - 1, x0:x1].mean(), 1 - ok[y0:y1, x0].mean(), 1 - ok[y0:y1, x1 - 1].mean()]
        k = int(np.argmax(t))
        if t[k] <= 0:
            break
        if k == 0: y0 += 1                                 # noqa: E701
        elif k == 1: y1 -= 1                               # noqa: E701
        elif k == 2: x0 += 1                               # noqa: E701
        else: x1 -= 1                                      # noqa: E701
    return x0, y0, x1, y1


def can_ong_kinh(L, B):
    """Evoto nắn méo ống kính khác macOS -> khung Evoto lệch PHỒNG / LÕM theo bán kính, phép co giãn đều không khớp (đo
    03/12: ống góc rộng lệch tới 2,7 % ở góc; nắn xong sai 0,2 px). Khớp co giãn + xoay + dịch + méo bán kính (r², r⁴) bền
    với điểm sai; khớp hơn RÕ RỆT mới nắn. Trả (B đưa về khung L và cắt gọn phần ngoài khung, báo cáo) hoặc (None, báo cáo)."""
    CANH = 1800
    sL, sB = min(1.0, CANH / max(L.shape[:2])), min(1.0, CANH / max(B.shape[:2]))
    cl = cv2.createCLAHE(2.0, (8, 8))
    xam = lambda X, s: cl.apply(cv2.resize(cv2.cvtColor(X, cv2.COLOR_BGR2GRAY), None, fx=s, fy=s,
                                           interpolation=cv2.INTER_AREA))
    sift = cv2.SIFT_create(8000)
    kL, dL = sift.detectAndCompute(xam(L, sL), None)
    kB, dB = sift.detectAndCompute(xam(B, sB), None)
    if dL is None or dB is None or len(kL) < 50 or len(kB) < 50:
        return None, {"bo_qua": "ít điểm"}
    m = [x[0] for x in cv2.BFMatcher().knnMatch(dL, dB, k=2) if len(x) == 2 and x[0].distance < 0.72 * x[1].distance]
    if len(m) < 150:
        return None, {"bo_qua": "ít điểm khớp"}
    p = np.float64([kL[a.queryIdx].pt for a in m]) / sL
    q = np.float64([kB[a.trainIdx].pt for a in m]) / sB
    H, W = L.shape[:2]
    A, _ = cv2.estimateAffinePartial2D(p, q, ransacReprojThreshold=2.0 / sB, maxIters=5000)
    if A is None:
        return None, {"bo_qua": "không căn được"}
    ng = 1.5 / sB
    e0 = np.linalg.norm(p @ A[:, :2].T + A[:, 2] - q, axis=1)
    c0, R0 = np.array([W, H]) / 2, np.hypot(W, H) / 2

    def cot(p):
        n = (p - c0) / R0
        r2 = (n ** 2).sum(1)
        o, l = np.zeros(len(n)), np.ones(len(n))
        return (np.column_stack([n[:, 0], -n[:, 1], n[:, 0] * r2, n[:, 0] * r2 ** 2, l, o]),
                np.column_stack([n[:, 1], n[:, 0], n[:, 1] * r2, n[:, 1] * r2 ** 2, o, l]))
    Mx, My = cot(p)
    MM, y, e, z = np.vstack([Mx, My]), np.r_[q[:, 0], q[:, 1]], e0, None
    for sc in (30, 20, 12, 8, 5, 4, 3, 2, 2, 2, 2):
        sc = sc / sB
        w = np.where(e < 2 * sc, 1 / (1 + (e / sc) ** 2), 0)
        if (w > 0).sum() < 100:
            return None, {"bo_qua": "không căn được"}
        w2 = np.r_[w, w]
        z = np.linalg.lstsq(MM * w2[:, None], y * w2, rcond=None)[0]
        e = np.hypot(Mx @ z - q[:, 0], My @ z - q[:, 1])
    t0, t1 = float((e0 < ng).mean()), float((e < ng).mean())
    bc = {"khop_phang": round(t0, 2), "khop_nan": round(t1, 2), "k": [round(float(v / z[0]), 4) for v in z[2:4]]}
    if t1 < 0.3 or t1 < t0 + 0.08 or abs(z[2] / z[0]) > 0.3 or abs(z[3] / z[0]) > 0.3:
        return None, bc
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    nx, ny = (gx - c0[0]) / R0, (gy - c0[1]) / R0
    r2 = nx * nx + ny * ny
    f = z[2] * r2 + z[3] * r2 * r2
    X = (z[0] * nx - z[1] * ny + f * nx + z[4]).astype(np.float32)
    Y = (z[0] * ny + z[1] * nx + f * ny + z[5]).astype(np.float32)
    ra = cv2.remap(B, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    ok = (X >= 1) & (Y >= 1) & (X <= B.shape[1] - 2) & (Y <= B.shape[0] - 2)
    x0, y0, x1, y1 = _hop_trong(ok)
    return ra[y0:y1, x0:x1].copy(), bc


def tim_logo(B, Lw):
    """Chữ logo "Evoto" (lớp phủ xám bán trong suốt, lặp chéo) + dòng trạng thái góc dưới trái trên bản xem trước:
    lệch sáng nhỏ, SẮC, gần như không đổi màu, ở chỗ ảnh Loop (đã bóp theo Evoto) PHẲNG – như _diem_la của học màu."""
    lab = lambda X: cv2.cvtColor(X.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    Lp, Lm = lab(Lw), lab(B)
    r = Lm - Lp
    rh = r - cv2.GaussianBlur(r, (0, 0), 5)
    g = Lp[..., 0]
    doc = cv2.GaussianBlur(cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 2)
    v = doc < np.percentile(doc, 55)
    nen = 1.4826 * float(np.median(np.abs(rh[..., 0][v]))) if v.any() else 1.0
    loai = v & (np.abs(rh[..., 0]) > max(1.2, 3.0 * nen)) & (np.hypot(rh[..., 1], rh[..., 2]) < 0.8 * np.abs(rh[..., 0]) + 1.0)
    loai = cv2.morphologyEx(loai.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    loai = cv2.dilate(loai, np.ones((5, 5), np.uint8)) > 0
    H, W = loai.shape
    loai[int(H * 0.965):, :int(W * 0.6)] = True
    return loai


BU_NEN = True               # trừ phần lệch màu CHUNG (đo ở dải nền sát quanh người) khỏi bản đồ sáng tối chân dung
NGUONG_DICH = (0.12, 0.35)  # dịch chuyển (px khung xem trước) dưới mức nhiễu của phép đo -> bỏ, tăng dần tới đủ
CA_ANH = True               # trường bóp hình trên CẢ ẢNH: Evoto kéo chân dài / người cao giãn cả dải ngang (nền lẫn người);
                            # chỉ học quanh người thì nền sát chân bị kéo theo còn nền xa đứng yên -> méo đường chân trời


def _nguong(Gx):
    """Dịch chuyển rất nhỏ là nhiễu của phép đo (ảnh Evoto gần như không bóp) -> bỏ êm, không làm méo thêm."""
    if not NGUONG_DICH:
        return Gx
    t0, t1 = NGUONG_DICH
    m = np.hypot(Gx[..., 0], Gx[..., 1])
    return Gx * np.clip((m - t0) / (t1 - t0), 0, 1)[..., None]


NGUONG_DAI = (0.3, 0.8)     # dải kéo dọc (px khung xem trước): dưới mức này là nhiễu đo -> bỏ êm


def dai_keo_doc(G, w, s):
    """Dải kéo DỌC trải hết chiều ngang ảnh (Evoto: chân dài, người cao, cổ dài – nền lẫn người dịch như nhau theo từng
    hàng, đo P1441647 / P1453290). Trả mảng H giá trị: độ dịch dọc của từng hàng = trung vị các điểm tin được, có chi tiết
    trong hàng (miễn nhiễm đốm sai ở vùng trơn / nhoè hậu cảnh), nội suy hàng thiếu, làm mượt, bỏ phần dưới mức nhiễu."""
    H, W = G.shape[:2]
    buoc = max(2, int(0.004 * s))
    ys, vs = [], []
    for y0 in range(0, H, buoc):
        m = w[y0:y0 + buoc] > 0.5
        if m.sum() < 0.04 * W * min(buoc, H - y0):
            continue
        ys.append(y0 + min(buoc, H - y0) / 2)
        vs.append(float(np.median(G[y0:y0 + buoc, :, 1][m])))
    if len(ys) < 8:
        return np.zeros(H, np.float32)
    p = np.interp(np.arange(H, dtype=np.float32), np.float32(ys), np.float32(vs)).astype(np.float32)
    p = cv2.GaussianBlur(p.reshape(-1, 1), (1, 0), 0.006 * s).ravel()
    t0, t1 = NGUONG_DAI
    return p * np.clip((np.abs(p) - t0) / (t1 - t0), 0, 1)


def hoc(L, B, nguoi, logo=None, bu_nen=None, _tra_khung=False, B_da=None):
    """L: Loop dựng (BGR uint8, màu đã học, chưa chân dung); B: bản xem trước Evoto có chân dung (BGR, đã bỏ logo; khung
    có thể lệch / bị cắt một dải / khác cỡ – tự căn); nguoi: mặt nạ người 0..1 cỡ L; logo: mặt nạ chữ logo của B (bool)
    hoặc None. Trả dict dữ liệu học (để luu / ap) + báo cáo; None nếu ảnh không có người; {"loi": ...} nếu khung Evoto
    không khớp ảnh gốc (không học bừa)."""
    H, W = L.shape[:2]
    s = max(H, W)
    ng = (nguoi > 0.2).astype(np.uint8)
    if not ng.any():
        return None
    # 0. đưa B về đúng khung L (co giãn đều + xoay + dịch theo điểm đặc trưng)
    Md, n_khop, ti_khop, sai_khop = can_dac_trung(L, B)
    if Md is None:
        if abs(B.shape[1] / B.shape[0] - W / H) > 0.004:
            return {"loi": "không căn được khung Evoto với ảnh gốc (ít điểm khớp, khung khác tỉ lệ)"}
        Md = np.diag([B.shape[1] / W, B.shape[0] / H, 1.0]).astype(np.float32)     # cùng khung -> chỉ đổi cỡ
    elif sai_khop > 1.0 or ti_khop < 0.25:
        return {"loi": f"khung Evoto không khớp ảnh gốc (khớp {ti_khop:.0%} điểm, sai {sai_khop:.1f} px)"}
    phu = cv2.warpPerspective(np.full(B.shape[:2], 255, np.uint8), Md, (W, H),
                              flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0) > 0
    B = cv2.warpPerspective(B, Md, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
    if logo is not None:
        logo = cv2.warpPerspective(logo.astype(np.uint8), Md, (W, H), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP) > 0
    phu = cv2.erode(phu.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    if (phu & (ng > 0)).sum() < 0.5 * ng.sum():
        return {"loi": "khung Evoto chỉ có một phần người trong ảnh gốc (ảnh đã cắt?) – không học"}
    phu_m = (cv2.GaussianBlur(phu.astype(np.float32), (0, 0), 0.006 * s) * phu)[..., None]   # mờ về 0 ở mép khung Evoto
    # 1. dòng quang học hai chiều: G (B(x) ≈ L(x + G)), G2 ngược lại -> độ tin cậy
    xl, xb = _xam_chuan(L), _xam_chuan(B)
    dis = _dis()
    G = dis.calc(xb, xl, None)
    G2 = dis.calc(xl, xb, None)
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    G2w = cv2.remap(G2, gx + G[..., 0], gy + G[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    sai = np.hypot(G[..., 0] + G2w[..., 0], G[..., 1] + G2w[..., 1])
    tin = np.exp(-(sai / 1.0) ** 2).astype(np.float32) * phu
    if logo is not None:
        tin[cv2.dilate(logo.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] *= 0.1
    # vùng người nới rộng (bóp chi tiết mặt / thân: làm mượt nhẹ); ngoài đó (nền, dải kéo chân): làm mượt thô
    vung = cv2.dilate(ng, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.05 * s) | 1,) * 2)).astype(np.float32)
    vung = cv2.GaussianBlur(vung, (0, 0), 0.012 * s)

    gL = cv2.cvtColor(L, cv2.COLOR_BGR2GRAY).astype(np.float32)
    doc_L = cv2.GaussianBlur(cv2.magnitude(cv2.Sobel(gL, cv2.CV_32F, 1, 0), cv2.Sobel(gL, cv2.CV_32F, 0, 1)), (0, 0), 2)
    chi_tiet = np.clip(doc_L / (float(np.percentile(doc_L, 50)) + 1e-3), 0, 1)

    def truong(tin):
        Gf = _nguong(_mo_chuan(G, tin * np.clip(vung * 2, 0, 1), max(1.5, 0.0012 * s)))
        if CA_ANH:                                         # ngoài vùng người: chỉ dải kéo dọc toàn ngang
            Gn = np.zeros_like(Gf)
            Gn[..., 1] = dai_keo_doc(G, tin * chi_tiet, s)[:, None]
            Gx = vung[..., None] * Gf + (1 - vung[..., None]) * Gn
        else:
            Gx = Gf * vung[..., None]
        return Gx * phu_m
    Gs = truong(tin)
    # 2. bản đồ sáng tối chân dung (sau khi bù bóp hình), tầng thấp, chỉ trong người, bỏ chữ logo
    Lw = cv2.remap(L, gx + Gs[..., 0], gy + Gs[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if logo is None:                                      # tìm chữ logo rồi làm lại trường bóp hình không có nó
        logo = tim_logo(B, Lw)
        tin[cv2.dilate(logo.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] *= 0.1
        Gs = truong(tin)
        Lw = cv2.remap(L, gx + Gs[..., 0], gy + Gs[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    lab = lambda X: cv2.cvtColor(X.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    D = lab(B) - lab(Lw)
    if (BU_NEN if bu_nen is None else bu_nen):
        # lệch màu chung giữa Loop và Evoto (màu chưa học / mượn màu): đo ở dải nền ngay quanh người rồi trừ ra -> bản
        # đồ chỉ còn phần Evoto làm riêng cho người, không thành viền quanh người khi màu nền hai bên khác nhau
        k1 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.015 * s) | 1,) * 2)
        k2 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(0.06 * s) | 1,) * 2)
        vanh = (cv2.dilate(ng, k2) > 0) & ~(cv2.dilate(ng, k1) > 0) & phu
        if logo is not None:
            vanh &= ~logo
        if vanh.sum() > 500:
            lech = np.median(D[vanh], axis=0)
            # chỉ trừ khi lệch RÕ (ảnh mượn màu / chưa học màu); màu đã khớp (ΔE nền < 1,5) thì giữ nguyên – đo 16 ảnh:
            # trừ cả khi đã khớp làm vùng mắt / môi kém đi ~0,05–0,1 ΔE
            if float(np.linalg.norm(lech)) >= 1.5:
                D -= lech[None, None, :]
    w_t = cv2.erode(ng, np.ones((3, 3), np.uint8)).astype(np.float32)
    if logo is not None:
        w_t[cv2.dilate(logo.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] = 0
    # chỗ còn lệch hình (dòng không tin được) không lấy sáng tối – tránh viền ma
    w_t *= np.clip(tin * 1.5, 0, 1)
    T = _mo_chuan(D, w_t, max(1.5, 0.0011 * s))
    ph = cv2.GaussianBlur(cv2.dilate(ng, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 0.004 * s)
    T *= np.clip(ph * 1.2, 0, 1)[..., None] * phu_m
    if B_da is not None:                                   # [EVO-16] khung Evoto có da, KHÔNG bóp: sáng tối đo ở chỗ hình trùng hẳn, rồi bóp theo
        du2 = hoc(L, B_da, nguoi, _tra_khung=True)
        if du2 and not du2.get("loi"):
            T = cv2.remap(du2["_T"], gx + Gs[..., 0], gy + Gs[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    T[..., 0] = np.clip(T[..., 0], -25, 25)
    T[..., 1:] = np.clip(T[..., 1:], -15, 15)
    # 3. đóng gói: khung bao phần có bóp / sáng tối, lưới cạnh dài LUOI, số nguyên (dịch chuyển 16 bit, sáng tối 8 bit)
    mag = np.hypot(Gs[..., 0], Gs[..., 1])
    co = (mag > 0.05) | (np.abs(T).max(axis=2) > 0.1)
    ys, xs = np.nonzero(co if co.any() else ng)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    k = LUOI / s
    sz = (max(2, round((x1 - x0) * k)), max(2, round((y1 - y0) * k)))
    # dịch chuyển lưu 16 bit (8 bit chặn ở ~16 px khung xem trước – kéo chân / người cao của Evoto vượt quá)
    g16 = np.clip(np.round(cv2.resize(Gs[y0:y1, x0:x1], sz, interpolation=cv2.INTER_AREA) * k / BUOC_G), -32767,
                  32767).astype(np.int16)
    tq = np.round(cv2.resize(T[y0:y1, x0:x1], sz, interpolation=cv2.INTER_AREA) / BUOC_T) * BUOC_T
    so_va = {}
    if VA_LO:                                              # vá lỗ ngay khi học (dò màu trên Loop đã bóp theo Evoto)
        try:
            gv = _lab_luoi(Lw[y0:y1, x0:x1], sz[0], sz[1])
            t0q = tq.astype(np.float32)
            tq = va_lo(t0q, gv, so_va, dai=_dai_duoi((x0 / W, y0 / H, x1 / W, y1 / H), sz[1], sz[0]))
            so_va["chap_va"] = round(diem_chap_va(tq, t0q, gv), 3)   # >= CHAP_VA_BO: lúc áp sẽ bỏ lớp sáng tối
        except Exception as e:                             # noqa: BLE001 – vá hỏng thì lưu bản đồ nguyên (lúc áp vá lại)
            so_va["loi"] = repr(e)[:120]
    t8 = np.clip(np.round(tq / BUOC_T), -127, 127).astype(np.int8)
    ngoai = (vung < 0.05) & phu
    bc = {"can_toan_canh": bool(n_khop), "dich_p95_px": round(float(np.percentile(mag[ng > 0], 95)), 2),
          "dich_max_px": round(float(mag.max()), 2), "co_khung": [W, H],
          "dich_nen_p95_px": round(float(np.percentile(mag[ngoai], 95)), 2) if ngoai.any() else 0.0,
          "tong_L_tv": round(float(np.median(T[..., 0][ng > 0])), 2),
          "tin_tv": round(float(np.median(tin[ng > 0])), 3),
          "logo_pt": round(float(logo.mean() * 100), 2) if logo is not None else None,
          "khop_dac_trung": int(n_khop), "ti_le_khop": round(ti_khop, 2),
          "sai_khop_px": None if sai_khop is None else round(sai_khop, 2),
          "ti_le_khung": round(float(np.hypot(Md[0, 0], Md[1, 0])), 4), "phu_khung_pt": round(float(phu.mean() * 100), 1),
          "va_lo_o": so_va.get("va_lo_o", 0), "mem_o": so_va.get("mem_o", 0), "dai_o": so_va.get("dai_o", 0), "va_lo_loi": so_va.get("loi"),
          "chap_va": so_va.get("chap_va")}
    du = {"hop": np.float32([x0 / W, y0 / H, x1 / W, y1 / H]), "G": g16, "T": t8, "luoi_k": np.float32(k),
          "co": np.int32([W, H]), "dau": dau_anh(L), "bc": bc}
    if so_va.get("chap_va") is not None:                  # chấm sẵn: lúc áp biết ngay có bỏ lớp sáng tối không
        du["chap_va"] = np.float32(so_va["chap_va"])
    if _tra_khung:                                         # cho go_bop: khung Evoto đã căn + trường bóp hình đầy đủ
        du["_B"], du["_Gs"], du["_phu"], du["_T"] = B, Gs, phu, T
    return du


def go_bop(L, B, nguoi):
    """HỌC MỘT LẦN từ khung Evoto để nguyên như khi xuất (màu + chân dung bật): trước khi học MÀU, căn khung Evoto về
    khung L (co giãn đều) và GỠ phần bóp hình (thon mặt, kéo chân dài – Evoto giãn cả dải nền) để cặp điểm ảnh
    Loop / Evoto đúng chỗ. L: Loop dựng cùng cỡ khung, CHƯA cần màu học (chỉ để dò hình); nguoi: mặt nạ người cỡ L.
    Trả (khung đã gỡ – cỡ L, báo cáo) hoặc (None, lý do) khi không có người / không căn được (học màu trên khung nguyên).
    Đo 03/12 (so ảnh Evoto xuất): học màu trên khung đã gỡ ngang khung tắt chân dung (da / mắt / môi / tóc < 0,1 ΔE,
    nền ~0,1 ΔE); không gỡ thì nền có ảnh lệch tới 2,6 ΔE."""
    du = hoc(L, B, nguoi, _tra_khung=True)
    if du is None:
        return None, "không có người"
    if du.get("loi"):
        return None, du["loi"]
    H, W = L.shape[:2]
    G = du["_Gs"]
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    # B(x) ≈ L(x + G(x))  ->  L(y) ≈ B(y − G(y)) (trường mượt, dịch nhỏ so với độ cong)
    X, Y = gx - G[..., 0], gy - G[..., 1]
    ra = cv2.remap(du["_B"], X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    # phần ngoài khung Evoto trong _B là ẢNH SOI GƯƠNG (BORDER_REFLECT) -> cắt bỏ, không thì học màu theo cặp điểm giả (áo
    # tím lấy màu da -> đốm vàng, P1076652)
    ok = cv2.remap(du["_phu"].astype(np.uint8), X, Y, cv2.INTER_NEAREST, borderValue=0) > 0
    x0, y0, x1, y1 = _hop_trong(ok)
    return ra[y0:y1, x0:x1].copy(), du["bc"]


# ---- VÁ LỖ bản đồ sáng tối (03/12) ----
# Lúc học, chỗ bị bỏ dữ liệu (chữ logo "Evoto", dòng quang học không tin được) rộng hơn tầm làm mượt thì bản đồ = 0 ->
# trên da được làm sáng mạnh (cổ +10…+14) hiện ĐỐM SẪM mép sắc, loang lổ (P1410172: dưới cổ vùng nhoè; P1453423: cánh tay).
# Lỗ thật: LÕI = 0 tròn cả 3 kênh (chỗ Evoto cố ý không chỉnh vẫn có nhiễu nhỏ, không bao giờ 0 tròn cả vùng), hoặc chỗ
# bị HỤT có MÉP DỐC ở chỗ ẢNH TRƠN (mặt nạ của Evoto mềm hoặc theo cạnh ảnh – không tạo mép như vậy). Vá: lõi + viền
# chuyển lấy theo ô có dữ liệu gần và CÙNG MÀU ảnh (da theo da; dây chuyền, tóc, áo, nền khác màu -> không lấy). Dải
# giữa dây chuyền và cổ áo P1410172 (Evoto không làm sáng, không lõi 0, mép thoải) giữ nguyên. Áp lúc dựng nên dữ liệu
# đã học không phải học lại; học mới thì vá luôn trước khi lưu.
# Bổ sung cùng ngày: (1) ở mép cổ / tay, ảnh vốn có cạnh mạnh nên phép so độ dốc bỏ sót – xét thêm HƯỚNG: mép bản đồ cắt
# ngang đường đồng mức của ảnh (răng cưa) cũng là mép giả; (2) vá xong còn sót ĐƯỜNG NỨT mảnh theo viền lỗ cũ và mép
# vùng sáng gãy khúc ở chỗ ảnh chuyển êm (vết nêm sẫm mép phải cổ P1410172, P1421906 má / cổ / cổ tay, vòng nâu trên tóc
# P1442301) -> làm mềm các mép giả QUANH LỖ ĐÃ VÁ bằng trung bình các ô cùng màu ảnh (chỉ trộn giá trị sẵn có, không tạo
# hình mới; không đụng chỗ xa lỗ – làm mềm khắp nơi thì in hình đốm nhoè hồng vào bản đồ).
VA_LO = True
VA_SC = 6.0                 # lệch màu (ΔE Lab của ảnh) còn coi là cùng chất liệu
VA_VIEN = 3                 # viền chuyển quanh lỗ (ô lưới)
VA_MEM_QUANH = 8            # làm mềm mép giả trong tầm này quanh lỗ đã vá (ô lưới)
# Dải DÒNG TRẠNG THÁI góc dưới trái bản xem trước Evoto: tim_logo bỏ 3,5 % đáy × 60 % trái khung ảnh -> bản đồ = 0 từ
# y ≈ 0,971, x ≤ 0,597 (đo 631 bản đồ: lệch < 0,002). Dải chạm mép lưới nên phép dò lỗ coi là nền ngoài người: 660/709
# bản đồ có người chạm dải -> KHUNG CHỮ NHẬT mép sắc ở đáy ảnh (váy / áo đỏ P1421515, P1441865, P1441893, P1441964,
# P1422037). Ô = 0 trong dải là lỗ: lấp dần từng lớp từ chỗ có dữ liệu (trên / phải) vào, theo ô cùng màu ảnh (nền vẫn 0).
DAI_Y, DAI_X = 0.962, 0.606
# Bản đồ HỎNG NẶNG (P1453421 nắng gắt váy trắng; vest đen / áo dài xanh đậm / tóc đen P1442030, P1441854, P1422040,
# P1422037, P1432493): Loop không khớp được hình với Evoto ở vùng trơn, bản đồ thành các mảng rời mép sắc (mảng nâu trên
# vest đen, đốm xanh giữa áo dài) – vá không cứu được. Đo độ CHẮP VÁ sau khi vá (diem_chap_va: tổng chiều dài mép giả
# mạnh); từ ngưỡng này thì BỎ lớp sáng tối của ảnh đó (giữ bóp hình) – ảnh sạch như khi tắt bản đồ; nên học lại ảnh đó.
CHAP_VA_BO = 2.0            # soi 24 ảnh: lành <= 1,7 (P1421552); loang rõ >= 2,08 (P1442028: đốm đen giữa vest);
                            # bỏ nhầm (an toàn – ảnh vẫn sạch, chỉ mất sáng tối Evoto): P1463698 2,42, P1421515 2,41


def _doc_luoi(X):
    gx = cv2.Sobel(X, cv2.CV_32F, 1, 0, ksize=3) / 8
    gy = cv2.Sobel(X, cv2.CV_32F, 0, 1, ksize=3) / 8
    return np.sqrt((gx ** 2 + gy ** 2).sum(-1)) if X.ndim == 3 else np.hypot(gx, gy)


def _doc_doc(T_L, I_L):
    """-> (độ dốc của bản đồ DỌC theo đường đồng mức của ảnh, độ dốc bản đồ, độ dốc ảnh) – kênh L."""
    tx = cv2.Sobel(T_L, cv2.CV_32F, 1, 0, ksize=3) / 8
    ty = cv2.Sobel(T_L, cv2.CV_32F, 0, 1, ksize=3) / 8
    ix = cv2.Sobel(I_L, cv2.CV_32F, 1, 0, ksize=3) / 8
    iy = cv2.Sobel(I_L, cv2.CV_32F, 0, 1, ksize=3) / 8
    gi = np.hypot(ix, iy)
    return np.abs(tx * (-iy) + ty * ix) / np.maximum(gi, 1e-6), np.hypot(tx, ty), gi


def _mep_gia(Tg, guide):
    """Ô có mép bản đồ mà ảnh không giải thích được: dốc ở chỗ ảnh trơn, hoặc cắt ngang đường đồng mức của ảnh."""
    Tf, Gf = Tg.astype(np.float32), guide.astype(np.float32)
    gT, gI = _doc_luoi(Tf), _doc_luoi(Gf)
    par, gTL, giL = _doc_doc(np.ascontiguousarray(Tf[..., 0]), np.ascontiguousarray(Gf[..., 0]))
    return (gT >= 1.0) & ((gT >= 0.5 * gI + 1.0) | ((giL >= 0.4) & (par >= np.maximum(0.7, 0.5 * gTL))))


def _tim_lo(Tg, guide):
    """-> (hat: ô là lỗ, lon: vùng 0 lớn – nền ngoài người, vẫn là dữ liệu = 0)."""
    hg, wg = Tg.shape[:2]
    Z = np.abs(Tg).max(axis=2) == 0
    a_max = max(150, int(0.0012 * hg * wg))
    n, nhan, st, _ = cv2.connectedComponentsWithStats(Z.astype(np.uint8), connectivity=8)
    lon_k = np.zeros(n, bool)
    lon_k[0] = True
    lon_k[1:] = st[1:, 4] > a_max
    lon = lon_k[nhan] & Z
    hat = Z & ~lon
    m = np.sqrt((Tg ** 2).sum(-1)).astype(np.float32)
    bao = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15)))
    P = ((bao - m) > 2.5) & (m < 0.6 * bao) & ~Z
    if P.any():
        gia = _mep_gia(Tg, guide)                           # mép dốc ở chỗ ảnh trơn / cắt ngang đường đồng mức ảnh
        P8 = P.astype(np.uint8)
        n2, nh2, st2, _ = cv2.connectedComponentsWithStats(P8, connectivity=8)
        dai = (cv2.dilate(P8, np.ones((5, 5), np.uint8)) > 0) & ~(cv2.erode(P8, np.ones((3, 3), np.uint8)) > 0)
        nh_d = cv2.dilate(nh2.astype(np.float32), np.ones((5, 5), np.uint8)).astype(np.int32)
        tong = np.bincount(nh_d[dai], minlength=n2)
        gia_k = np.bincount(nh_d[dai & gia], minlength=n2)
        ok = (gia_k >= 0.35 * np.maximum(tong, 1)) & (st2[:, 4] <= 400)
        ok[0] = False
        hat |= ok[nh2]
    return hat, lon


def _tron(Tg, guide, ty, tx, du, R_, ss):
    """Trung bình có trọng số (gần + cùng màu ảnh) các ô dữ liệu quanh ô (ty, tx) -> (giá trị, trọng số lớn nhất)."""
    hg, wg = Tg.shape[:2]
    gt = guide[ty, tx]
    acc = np.zeros((len(ty), 3), np.float32)
    ws = np.zeros(len(ty), np.float32)
    wm = np.zeros(len(ty), np.float32)
    ss2, sc2 = 2 * ss * ss, 2 * VA_SC * VA_SC
    for dy in range(-R_, R_ + 1):
        for dx in range(-R_, R_ + 1):
            d2 = dy * dy + dx * dx
            if d2 > R_ * R_ or (max(abs(dy), abs(dx)) > 3 and (dy % 2 or dx % 2)):
                continue
            yy, xx = ty + dy, tx + dx
            trong = (yy >= 0) & (yy < hg) & (xx >= 0) & (xx < wg)
            yy, xx = np.clip(yy, 0, hg - 1), np.clip(xx, 0, wg - 1)
            v = trong & du[yy, xx]
            if not v.any():
                continue
            w = np.exp(-d2 / ss2 - ((guide[yy, xx] - gt) ** 2).sum(-1) / sc2) * v
            acc += w[:, None] * Tg[yy, xx]
            ws += w
            np.maximum(wm, w, out=wm)
    return acc / np.maximum(ws, 1e-12)[:, None], wm


def _song_phuong(Tf, Gf, ty, tx, R_=5, ss=2.5):
    """Trung bình (gần + cùng màu ảnh) các ô quanh (ty, tx), gồm cả chính ô đó – chỉ trộn giá trị sẵn có."""
    hg, wg = Tf.shape[:2]
    gt = Gf[ty, tx]
    acc = np.zeros((len(ty), Tf.shape[2]), np.float32)
    ws = np.zeros(len(ty), np.float32)
    ss2, sc2 = 2 * ss * ss, 2 * VA_SC * VA_SC
    for dy in range(-R_, R_ + 1):
        for dx in range(-R_, R_ + 1):
            d2 = dy * dy + dx * dx
            if d2 > R_ * R_:
                continue
            yy, xx = np.clip(ty + dy, 0, hg - 1), np.clip(tx + dx, 0, wg - 1)
            w = np.exp(-d2 / ss2 - ((Gf[yy, xx] - gt) ** 2).sum(-1) / sc2)
            acc += w[:, None] * Tf[yy, xx]
            ws += w
    return acc / ws[:, None]


def _dai_duoi(hop, hg, wg):
    """Mặt nạ (lưới hg×wg) dải dòng trạng thái Evoto đã bỏ lúc học – theo khung 'hop' (toạ độ tương đối của ảnh)."""
    x0, y0, x1, y1 = (float(v) for v in hop)
    yr = y0 + (np.arange(hg) + 0.5) / hg * (y1 - y0)
    xr = x0 + (np.arange(wg) + 0.5) / wg * (x1 - x0)
    return (yr >= DAI_Y)[:, None] & (xr <= DAI_X)[None, :]


def va_lo(Tg, guide, bc=None, dai=None):
    """Tg: lưới sáng tối (hg×wg×3, float, đơn vị Lab); guide: ảnh đang dựng cùng lưới (Lab float, CHƯA cộng sáng tối);
    dai: mặt nạ dải đã bỏ dữ liệu lúc học (_dai_duoi) hoặc None. Trả lưới đã vá (bản mới; Tg giữ nguyên). ~0,2 s."""
    hg, wg = Tg.shape[:2]
    hat, lon = _tim_lo(Tg, guide)
    Z = np.abs(Tg).max(axis=2) == 0
    dz = (dai & Z) if dai is not None else np.zeros_like(Z)  # ô 0 trong dải trạng thái: lỗ dù chạm mép lưới
    lon &= ~dz
    if not hat.any() and not dz.any():
        return Tg
    m = np.sqrt((Tg ** 2).sum(-1)).astype(np.float32)
    bao = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15)))
    hut = (bao - m) > 0.8                                   # ô bị hụt so với xung quanh (viền chuyển của lỗ)
    ke = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * VA_VIEN + 1, 2 * VA_VIEN + 1))
    F = (cv2.dilate(hat.astype(np.uint8), ke) > 0) & (hut | hat)
    du = ~F & ~dz & (~Z | lon)                              # ô dữ liệu: ngoài vùng vá; nền 0 lớn vẫn là dữ liệu (= 0)
    n, nhan, st, _ = cv2.connectedComponentsWithStats(hat.astype(np.uint8), connectivity=8)
    lon_lo = np.zeros(n, bool)
    lon_lo[1:] = st[1:, 4] > 80
    out = Tg.copy()
    dem = [0]

    def dat(ty, tx, val, wm):
        ok = wm > 0.05                                      # có ô cùng màu đủ gần (khác chất liệu -> giữ nguyên)
        cu = Tg[ty, tx]
        moi = np.where(hat[ty, tx][:, None], val,           # lỗ: thay hẳn; viền: chỉ nâng phần bị hụt
                       np.where((np.abs(val).max(-1) > np.abs(cu).max(-1))[:, None], val, cu))
        out[ty[ok], tx[ok]] = moi[ok]
        dem[0] += int(ok.sum())
    # lỗ nhỏ: một lượt chung
    ty, tx = np.nonzero((cv2.dilate((~lon_lo[nhan] & hat).astype(np.uint8), ke) > 0) & F)
    if len(ty):
        dat(ty, tx, *_tron(Tg, guide, ty, tx, du, 7, 3.5))
    # lỗ lớn: từng lỗ, tầm lấy rộng theo cỡ lỗ
    for k in np.nonzero(lon_lo)[0]:
        x, y, w_, h_, a = st[k]
        r = int(np.clip(1.5 * np.sqrt(a), 6, 24)) + VA_VIEN
        x0, y0, x1, y1 = max(0, x - r), max(0, y - r), min(wg, x + w_ + r), min(hg, y + h_ + r)
        vung = (cv2.dilate((nhan[y0:y1, x0:x1] == k).astype(np.uint8), ke) > 0) & F[y0:y1, x0:x1]
        hy, hx = np.nonzero(vung)
        dy, dx = np.nonzero(du[y0:y1, x0:x1])
        if len(dy) == 0:
            continue
        if len(dy) > 1200:
            s_ = int(np.ceil(np.sqrt(len(dy) / 1200)))
            giu = (dy % s_ == 0) & (dx % s_ == 0)
            dy, dx = dy[giu], dx[giu]
        g = guide[y0:y1, x0:x1]
        ph, pd = np.stack([hy, hx], 1).astype(np.float32), np.stack([dy, dx], 1).astype(np.float32)
        gh, gd = g[hy, hx], g[dy, dx]
        d2 = (ph * ph).sum(1)[:, None] + (pd * pd).sum(1)[None, :] - 2 * ph @ pd.T
        c2 = (gh * gh).sum(1)[:, None] + (gd * gd).sum(1)[None, :] - 2 * gh @ gd.T
        ss = max(2.5, 0.8 * np.sqrt(a)) + VA_VIEN
        wt = np.exp(-(np.maximum(d2, 0) / (2 * ss * ss) + np.maximum(c2, 0) / (2 * VA_SC * VA_SC)))
        dat(hy + y0, hx + x0, (wt @ Tg[y0:y1, x0:x1][dy, dx]) / np.maximum(wt.sum(1), 1e-12)[:, None], wt.max(1))
    # dải trạng thái: lấp từng lớp từ ô có dữ liệu (người / nền = 0, kể cả lỗ vừa vá) vào, theo ô gần cùng màu ảnh
    so_dai = 0
    if dz.any():
        con = dz.copy()
        dd = ~dz & ((np.abs(out).max(axis=2) > 0) | lon)
        k3 = np.ones((3, 3), np.uint8)
        for _ in range(400):
            bien = con & (cv2.dilate(dd.astype(np.uint8), k3) > 0)
            if not bien.any():
                break
            ty, tx = np.nonzero(bien)
            val, wm = _tron(out, guide, ty, tx, dd, 7, 3.5)
            ok = wm > 0.05                                  # không có ô cùng màu gần -> để 0 (chất liệu khác)
            out[ty[ok], tx[ok]] = val[ok]
            dd[ty[ok], tx[ok]] = True
            con[ty, tx] = False
            so_dai += int(ok.sum())
    # làm mềm mép giả còn lại QUANH LỖ (đường nứt theo viền lỗ cũ, mép vùng sáng gãy khúc ở chỗ ảnh chuyển êm)
    gia = _mep_gia(out, guide) & (cv2.dilate((hat | dz).astype(np.uint8), cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (2 * VA_MEM_QUANH + 1, 2 * VA_MEM_QUANH + 1))) > 0)
    so_mem = 0
    if gia.any():
        beta = np.clip(cv2.GaussianBlur(gia.astype(np.float32), (0, 0), 2.0) * 2.5, 0, 1)
        ty, tx = np.nonzero(beta > 0.02)
        Tf, Gf = out.astype(np.float32), guide.astype(np.float32)
        tb = _song_phuong(Tf, Gf, ty, tx)
        out[ty, tx] = Tf[ty, tx] + beta[ty, tx][:, None] * (tb - Tf[ty, tx])
        so_mem = int(len(ty))
    if bc is not None:
        bc["va_lo_o"] = dem[0]
        bc["mem_o"] = so_mem
        bc["dai_o"] = so_dai
    return out


def _lab_luoi(anh, wg, hg):
    g = cv2.resize(anh, (wg, hg), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(cv2.GaussianBlur(g, (0, 0), 0.8).astype(np.float32) / 255, cv2.COLOR_BGR2LAB)


def diem_chap_va(Tv, T0, guide):
    """Độ chắp vá của bản đồ ĐÃ VÁ Tv = tổng chiều dài các MÉP GIẢ MẠNH: bậc sáng tối >= 3 L (qua ~4 ô) cắt qua chỗ ảnh
    trơn mà ảnh không giải thích được (_mep_gia), chỉ tính mép liền dài >= 2 % cạnh lưới; đơn vị = cạnh dài lưới.
    Soi tận mắt 24 ảnh (có / tắt bản đồ): lành <= 1,7; mảng loang rõ >= 2,08 (P1442028 đốm đen giữa vest; P1453421,
    P1442030, P1441854, P1422040, P1422037, P1432493, P1453446 >= 3,9). Dốc thoải / đổi đều cả mảng áo không tính."""
    Sp = np.abs(T0).max(axis=2) > 0
    if Sp.sum() < 5000:                                     # người quá nhỏ – vết (nếu có) cũng nhỏ, không xét
        return 0.0
    Tf = Tv.astype(np.float32)
    gia = _mep_gia(Tf, guide) & Sp
    if not gia.any():
        return 0.0
    P = np.pad(cv2.GaussianBlur(np.ascontiguousarray(Tf[..., 0]), (0, 0), 1.0), 2, mode="edge")
    buoc = np.maximum(np.abs(P[2:-2, 4:] - P[2:-2, :-4]), np.abs(P[4:, 2:-2] - P[:-4, 2:-2]))
    E = gia & (buoc >= 3.0) & (_doc_luoi(guide.astype(np.float32)) < 1.5)
    if not E.any():
        return 0.0
    n, nh = cv2.connectedComponents(cv2.dilate(E.astype(np.uint8), np.ones((3, 3), np.uint8)), connectivity=8)
    dem = np.bincount(nh[E], minlength=n)[1:]
    L = float(max(Tv.shape[:2]))
    return float(dem[dem >= 0.02 * L].sum() / L)


def _T_da_va(du, anh):
    """Lưới sáng tối (float) đã vá lỗ – tính một lần cho mỗi dữ liệu đã đọc (lưu trong du), anh: vùng ảnh ứng với lưới.
    Kèm du["_chap_va"]: độ chắp vá sau khi vá (để bỏ bản đồ hỏng nặng)."""
    Tg = du.get("_T_va")
    if Tg is None:
        T0 = du["T"].astype(np.float32) * BUOC_T
        Tg, du["_chap_va"] = T0, 0.0
        if VA_LO:
            try:
                g = _lab_luoi(anh, T0.shape[1], T0.shape[0])
                Tg = va_lo(T0, g, dai=_dai_duoi(du["hop"], *T0.shape[:2]))
                du["_chap_va"] = diem_chap_va(Tg, T0, g)
            except Exception as e:                          # noqa: BLE001 – vá hỏng thì dùng nguyên bản đồ
                import sys
                print("Vá lỗ bản đồ chân dung lỗi:", e, file=sys.stderr)
        du["_T_va"] = Tg
    return Tg


def luu(duong, du):
    tam = duong + ".tam.npz"
    them = {"chap_va": np.float32(du["chap_va"])} if du.get("chap_va") is not None else {}
    np.savez_compressed(tam, hop=du["hop"], G=du["G"], T=du["T"], luoi_k=du["luoi_k"], co=du["co"], dau=du["dau"], **them)
    os.replace(tam, duong)


# Điểm chắp vá CHẤM SẴN cho từng bản đồ – để biết TRƯỚC khi dựng có bỏ lớp sáng tối không (Da mới tắt phần tông da khi
# có lớp sáng tối chân dung; bỏ lớp mà Da mới vẫn tắt thì ảnh mất cả hai) và để quyết định không đổi theo cỡ dựng.
# Bản đồ học từ 03/12: khoá chap_va trong tệp (chấm lúc học). Bản đồ học trước đó: chỉ mục _chap_va.json cùng thư mục,
# chấm một lần bằng ảnh dựng thật ({tệp: {"dau_T": mã băm T, "diem": điểm}}, hoặc "duoi": cận trên ước bằng khung Evoto
# khi cận trên đã dưới ngưỡng). Không có cả hai -> lúc áp tự chấm (lần dựng đầu Da mới vẫn tắt phần tông da).
CHI_MUC_CHAP_VA = "_chap_va.json"
_CM = {}


def _chi_muc(thu):
    duong = os.path.join(thu, CHI_MUC_CHAP_VA)
    try:
        t = os.path.getmtime(duong)
    except OSError:
        return {}
    if _CM.get(thu, (None,))[0] != t:
        try:
            with open(duong, encoding="utf-8") as f:
                _CM[thu] = (t, json.load(f))
        except Exception:                                  # noqa: BLE001 – chỉ mục hỏng: coi như chưa chấm
            _CM[thu] = (t, {})
    return _CM[thu][1]


def dau_T(T):
    """Mã băm bản đồ sáng tối (khớp đúng bản đồ đã chấm; học lại là khác)."""
    return hashlib.md5(np.ascontiguousarray(T).tobytes()).hexdigest()[:16]


def _diem_san(duong, du):
    """-> (điểm chấm sẵn hoặc None, cận trên hoặc None)."""
    if "chap_va" in du:
        return float(du["chap_va"]), None
    m = _chi_muc(os.path.dirname(duong)).get(os.path.basename(duong))
    if not m or m.get("dau_T") != dau_T(du["T"]):
        return None, None
    return (None if m.get("diem") is None else float(m["diem"])), (None if m.get("duoi") is None else float(m["duoi"]))


def bo_sang_toi(du):
    """Có bỏ lớp sáng tối của bản đồ này không: True / False; None = chưa chấm sẵn (lúc áp tự chấm)."""
    if du is None:
        return False
    s = du.get("_diem_san")
    if s is not None:
        return s >= CHAP_VA_BO
    u = du.get("_duoi")
    if u is not None and u < CHAP_VA_BO:
        return False
    return None


def doc(duong):
    try:
        t = os.path.getmtime(duong)
    except OSError:
        return None
    if _BD.get(duong, (None,))[0] != t:
        z = np.load(duong)
        du = {k: z[k] for k in z.files}
        try:
            du["_diem_san"], du["_duoi"] = _diem_san(duong, du)
        except Exception:                                  # noqa: BLE001
            du["_diem_san"] = du["_duoi"] = None
        _BD[duong] = (t, du)
        while len(_BD) > 6:
            _BD.pop(next(iter(_BD)))
    return _BD[duong][1]


def ap(img, du, muc_dang=1.0, muc_tong=1.0):
    """Áp lên ảnh BGR uint8 (cả ảnh, cỡ bất kỳ – toạ độ tương đối). Bóp hình rồi cộng sáng tối."""
    if du is None or (muc_dang <= 0 and muc_tong <= 0):
        return img
    H, W = img.shape[:2]
    x0, y0, x1, y1 = du["hop"]
    X0, Y0 = int(round(x0 * W)), int(round(y0 * H))
    X1, Y1 = min(W, int(round(x1 * W))), min(H, int(round(y1 * H)))
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return img
    # lề để bóp hình lấy được điểm ngoài khung (dịch tối đa ~ vài % cạnh)
    le = int(0.03 * max(H, W))
    a0, b0, a1, b1 = max(0, X0 - le), max(0, Y0 - le), min(W, X1 + le), min(H, Y1 + le)
    vung = img[b0:b1, a0:a1]
    h, w = vung.shape[:2]
    ty = max(H, W) / float(max(du["co"]))           # đổi đơn vị dịch chuyển: lưới -> ảnh này
    k = float(du["luoi_k"])
    G = cv2.resize(du["G"].astype(np.float32) * BUOC_G / k * ty, (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_CUBIC)
    Gf = np.zeros((h, w, 2), np.float32)
    Gf[Y0 - b0:Y1 - b0, X0 - a0:X1 - a0] = G
    out = img.copy()
    ra = vung
    if muc_dang > 0 and np.abs(Gf).max() > 0.05:
        gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        ra = cv2.remap(vung, gx + Gf[..., 0] * muc_dang, gy + Gf[..., 1] * muc_dang, cv2.INTER_CUBIC,
                       borderMode=cv2.BORDER_REFLECT)
    nz = np.abs(du["T"]).max(axis=2) > 0
    Tv = None
    if muc_tong > 0 and nz.any():
        bo = bo_sang_toi(du)
        if not bo:
            # bản đồ đã vá lỗ (dò màu trên ảnh SAU bóp hình – đúng toạ độ của bản đồ)
            Tv = _T_da_va(du, ra[Y0 - b0:Y1 - b0, X0 - a0:X1 - a0])
            if bo is None and du.get("_chap_va", 0.0) >= CHAP_VA_BO:   # chưa chấm sẵn: chấm lúc áp, nhớ cho lần sau
                du["_diem_san"], bo, Tv = float(du["_chap_va"]), True, None
        if bo:
            THONG_KE["bo_sang_toi"] = (f"bản đồ sáng tối học được bị chắp vá (điểm {du.get('_diem_san', 0):.2f}, ngưỡng "
                                       f"{CHAP_VA_BO:g}) – bỏ lớp sáng tối, giữ bóp hình, Da mới lo tông da; nên học lại "
                                       "ảnh này")
    if Tv is not None:
        T = cv2.resize(Tv, (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_CUBIC)
        Tf = np.zeros((h, w, 3), np.float32)
        Tf[Y0 - b0:Y1 - b0, X0 - a0:X1 - a0] = T
        # sáng tối chỉ có trong người: đổi Lab đúng khung bao phần đó (trường bóp hình có thể trải cả ảnh)
        hg, wg = nz.shape
        r, c = np.nonzero(nz.any(axis=1))[0], np.nonzero(nz.any(axis=0))[0]
        r0 = max(0, Y0 - b0 + int((r[0] - 1) * (Y1 - Y0) / hg)); r1 = min(h, Y0 - b0 + int((r[-1] + 2) * (Y1 - Y0) / hg) + 1)
        c0 = max(0, X0 - a0 + int((c[0] - 1) * (X1 - X0) / wg)); c1 = min(w, X0 - a0 + int((c[-1] + 2) * (X1 - X0) / wg) + 1)
        if ra is vung:
            ra = vung.copy()
        lab = cv2.cvtColor(ra[r0:r1, c0:c1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        lab += Tf[r0:r1, c0:c1] * muc_tong
        lab[..., 0] = np.clip(lab[..., 0], 0, 100)
        ra[r0:r1, c0:c1] = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
    out[b0:b1, a0:a1] = ra
    return out
