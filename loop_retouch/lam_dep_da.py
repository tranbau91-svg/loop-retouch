#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lam_dep_da.py – LÀM ĐẸP DA kiểu retouch chuyên nghiệp (tách tầng tần số) cho Loop Retouch.

Bản cũ (loi_chinh_anh.da_va_mau_mat bước 3–4) yếu vì:
  - xoá mụn: lọc trung vị cỡ lớn, chỉ bắt đốm TỐI hơn > 5 L* – mụn đỏ / thâm đỏ (đỏ hơn nhưng không tối) bị bỏ sót,
    và mỗi đốm chỉ được pha một phần nên còn vết;
  - mịn da: một lớp bilateral trên ảnh 8-bit rồi cộng lại "vân" – không tách tầng nên vừa làm bệt lỗ chân lông vừa
    không xoá được mảng loang / gồ ghề tầm trung;
  - nếp nhăn: không có.

Cách làm ở đây (mọi thang đo theo bề rộng mặt fw – mặt to nhỏ đều như nhau), trên L*a*b* số thực:
  1. XOÁ MỤN / ĐỐM: đốm tối = đóng hình thái (closing) − L; đốm đỏ = a* − mở hình thái (opening). Chuẩn hoá theo nhiễu
     da của chính mặt đó, lọc theo cỡ & độ tròn (đường dài là nếp nhăn, không phải mụn). VÁ: tầng nền (đã bỏ vân) được
     điền từ xung quanh (inpaint), tầng vân lấy từ mảng da lành ngay cạnh -> chỗ vá vẫn có lỗ chân lông, không bị bệt.
  2. XOÁ NẾP NHĂN: tìm rãnh tối dạng đường bằng ma trận Hessian ở 3 thang (nhăn mảnh khoé mắt -> rãnh trán, rãnh cười),
     lấp rãnh bằng đóng hình thái theo đúng độ sâu rãnh; giữ tầng vân để không mất kết cấu.
  3. MỊN DA: tách 4 tầng – vân/lỗ chân lông (D0), gồ ghề nhỏ (D1), loang lổ (D2), khối (nền). Giảm D1, D2 (và màu a*b*
     của chúng: đều màu, bớt ửng đỏ), GIỮ D0 (theo thanh "giữ vân da") và GIỮ khối; chỗ có đường nét mạnh (sống mũi,
     viền hàm) giảm ít hơn để không mất 3D.
Không đụng mắt, mày, môi, tóc, nền: mọi bước nhân với mặt nạ da mặt (đã trừ mắt, mày, môi).
"""
import cv2
import numpy as np


def _g(x, s):
    """Làm mờ Gaussian; bán kính lớn (mặt cận 1700 px: σ tới ~100 px) tính trên ảnh thu nhỏ rồi phóng lại – kết quả mượt
    như nhau, nhanh hơn nhiều lần."""
    s = max(0.3, float(s))
    if s > 12 and min(x.shape[:2]) >= 96:
        q = int(min(8, s // 4))
        H, W = x.shape[:2]
        nho = cv2.resize(x, (max(8, W // q), max(8, H // q)), interpolation=cv2.INTER_AREA)
        return cv2.resize(cv2.GaussianBlur(nho, (0, 0), s / q), (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(x, (0, 0), s)


def _ellipse(k):
    k = max(3, int(k) | 1)
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def _nhieu_da(L, da):
    """Độ nhiễu / vân da điển hình của mặt này (để ngưỡng tự thích ứng với ISO, độ nét, cỡ mặt)."""
    hp = L - _g(L, 1.2)
    v = np.abs(hp[da])
    return float(np.median(v) * 1.4826) if v.size > 50 else 1.0


def tim_mun(lab, da, fw, muc):
    """Mặt nạ (0..1) các nốt mụn / đốm thâm / đốm đỏ trong vùng da. muc 0..1: càng cao càng bắt nhiều đốm nhạt.
    Hai thang: nốt nhỏ (mụn, nốt ruồi, hạt sần) và vết thâm mụn cỡ lớn hơn (EVOTO xoá cả hai – S52 P1453105)."""
    mk = _tim_mun_1(lab, da, fw, muc, fw / 22, (fw / 260) ** 2, (fw / 10) ** 2)
    if muc >= 0.5:
        lon = _tim_mun_1(lab, da, fw, muc * 0.85, fw / 11, (fw / 60) ** 2, (fw / 6) ** 2)
        mk = np.maximum(mk, lon)
    return mk


def _tim_mun_1(lab, da, fw, muc, k_hinh, a_min, a_max):
    L, A = lab[..., 0], lab[..., 1]
    k = max(5, int(k_hinh))
    nen_L = cv2.morphologyEx(_g(L, 0.8), cv2.MORPH_CLOSE, _ellipse(k))
    nen_A = cv2.morphologyEx(_g(A, 0.8), cv2.MORPH_OPEN, _ellipse(k))
    toi = _g(nen_L - L, 0.8)                      # sâu hơn nền bao nhiêu L*
    do = _g(A - nen_A, 0.8)                       # đỏ hơn nền bao nhiêu a*
    sig = max(0.6, _nhieu_da(L, da))
    nguong_t = max(2.0, sig * (4.2 - 2.4 * muc))
    nguong_d = max(1.6, (3.6 - 2.0 * muc))
    da = cv2.erode(da.astype(np.uint8), _ellipse(max(3, fw / 28))) > 0      # chừa xa mép mắt, mày, môi (kẻ mắt, chân mi)
    ung = ((toi > nguong_t) | ((do > nguong_d) & (toi > -1.0))) & da
    ung = cv2.morphologyEx(ung.astype(np.uint8), cv2.MORPH_OPEN, _ellipse(max(3, fw / 300)))
    n, nhan, tk, _ = cv2.connectedComponentsWithStats(ung, 8)
    mk = np.zeros(L.shape, np.uint8)
    for i in range(1, n):
        x, y, w, h, a = tk[i]
        if not a_min <= a <= a_max:
            continue
        dai = max(w, h) / max(1, min(w, h))
        if dai > 3.2 or a < 0.35 * w * h:         # dài / mảnh: nếp nhăn, sợi tóc – không phải mụn
            continue
        mk[nhan == i] = 1
    mk = cv2.dilate(mk, _ellipse(max(3, fw / 90)))
    return mk


def _va(kenh, mk, r):
    """Điền vùng mk từ xung quanh (inpaint Telea trên số thực)."""
    if not mk.any():
        return kenh
    lo, hi = float(kenh.min()), float(kenh.max())
    s = 65535.0 / max(1e-3, hi - lo)
    k16 = np.clip((kenh - lo) * s, 0, 65535).astype(np.uint16)
    try:
        out = cv2.inpaint(k16, mk, max(2, int(r)), cv2.INPAINT_TELEA).astype(np.float32) / s + lo
    except cv2.error:
        out = cv2.inpaint(np.clip(kenh / max(hi, 1) * 255, 0, 255).astype(np.uint8), mk, max(2, int(r)),
                          cv2.INPAINT_TELEA).astype(np.float32) / 255 * max(hi, 1)
    return out


def _van_muon(van, mk, da, fw):
    """Tầng vân cho chỗ vá: mượn từ mảng da lành bên cạnh (dịch một đoạn bằng cỡ đốm) – không để chỗ vá trơn bệt."""
    out = van.copy()
    n, nhan, tk, _ = cv2.connectedComponentsWithStats(mk, 8)
    H, W = van.shape
    for i in range(1, n):
        x, y, w, h, _ = tk[i]
        d = int(max(w, h) * 1.3) + 2
        tot, chon = -1, None
        for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d), (d, d), (-d, -d), (d, -d), (-d, d)):
            x2, y2 = x + dx, y + dy
            if x2 < 0 or y2 < 0 or x2 + w > W or y2 + h > H:
                continue
            o = (da[y2:y2 + h, x2:x2 + w] & (mk[y2:y2 + h, x2:x2 + w] == 0)).mean()
            if o > tot:
                tot, chon = o, (x2, y2)
        vung = nhan[y:y + h, x:x + w] == i
        if chon is not None and tot > 0.6:
            src = van[chon[1]:chon[1] + h, chon[0]:chon[0] + w]
            out[y:y + h, x:x + w][vung] = src[vung]
        else:
            out[y:y + h, x:x + w][vung] *= 0.4
    return out


def xoa_mun(lab, da_f, fw, muc):
    """Tìm và vá mụn / đốm. lab: L*a*b* số thực (L 0..100). da_f: mặt nạ da 0..1. Trả (lab mới, số đốm)."""
    da = da_f > 0.5
    mk = tim_mun(lab, da, fw, muc)
    if not mk.any():
        return lab, 0
    s_van = max(0.7, fw / 320)
    out = lab.copy()
    for c in range(3):
        k = lab[..., c]
        van = k - _g(k, s_van)
        nen = _va(k - van, mk, fw / 40)
        van2 = _van_muon(van, mk, da, fw) if c == 0 else van * (1 - mk)
        out[..., c] = nen + van2
    # chuyển mềm ở mép vá
    a = _g(mk.astype(np.float32), max(0.8, fw / 250))[..., None] * np.clip(0.55 + 0.6 * muc, 0, 1)
    so = cv2.connectedComponents(mk, connectivity=8)[0] - 1
    return lab * (1 - a) + out * a, so


def tim_nep_nhan(L, da, fw):
    L = L.astype(np.float32)
    """Bản đồ rãnh tối dạng đường (0..1) – Hessian 3 thang, chỉ lấy rãnh (trị riêng lớn dương, trị riêng nhỏ ~ 0)."""
    tong = np.zeros_like(L)
    for s in (fw / 300, fw / 190, fw / 120):
        s = max(0.8, s)
        Ls = _g(L, s)
        dxx = cv2.Sobel(Ls, cv2.CV_32F, 2, 0, ksize=3)
        dyy = cv2.Sobel(Ls, cv2.CV_32F, 0, 2, ksize=3)
        dxy = cv2.Sobel(Ls, cv2.CV_32F, 1, 1, ksize=3)
        t = (dxx + dyy) / 2
        r = np.sqrt(((dxx - dyy) / 2) ** 2 + dxy ** 2)
        l1, l2 = t + r, t - r                      # l1 ≥ l2; rãnh tối: l1 > 0 lớn, |l2| nhỏ
        R = np.clip(l1, 0, None) * np.exp(-(l2 / (l1 + 1e-6)) ** 2 * 2.0) * s * s
        tong = np.maximum(tong, R)
    v = tong[da]
    if v.size < 50:
        return np.zeros_like(L)
    nen = float(np.percentile(v, 75)) + 1e-3
    return np.clip((tong / nen - 1.6) / 3.0, 0, 1) * da


def xoa_nep_nhan(lab, da_f, fw, muc):
    da = da_f > 0.4
    L = lab[..., 0]
    s_van = max(0.7, fw / 320)
    van = L - _g(L, s_van)
    nen = L - van
    m = tim_nep_nhan(L, da, fw)
    m = _g(cv2.dilate(m, _ellipse(max(3, fw / 160))), max(0.8, fw / 300))
    lap = nen
    for k in (fw / 110, fw / 60):                  # lấp rãnh mảnh trước, rãnh vừa (trán, đuôi mắt) sau
        lap = np.maximum(lap, cv2.morphologyEx(_g(lap, 0.8), cv2.MORPH_CLOSE, _ellipse(max(3, k))))
    sau = np.clip(lap - nen, 0, 7)                 # chỉ nâng phần trũng, tối đa 7 L* (không lấp khối mặt)
    out = lab.copy()
    out[..., 0] = nen + sau * m * da_f * min(1.0, muc * 1.1) + van * (1 - 0.25 * m * muc)
    return out, float((m > 0.3).mean())


def min_da(lab, da_f, fw, muc, giu_van, giu_d0=False):
    """Mịn da tách 4 tầng. muc 0..1; giu_van 0..1 (mức giữ lỗ chân lông / vân da). giu_d0: không đụng tầng vân
    (khi tầng vân được xử lý riêng ở độ phân giải gốc)."""
    s1, s2, s3 = max(0.7, fw / 320), max(1.5, fw / 70), max(4.0, fw / 16)
    out = lab.copy()
    L = lab[..., 0]
    g2 = _g(L, s2)
    canh = np.hypot(cv2.Sobel(g2, cv2.CV_32F, 1, 0), cv2.Sobel(g2, cv2.CV_32F, 0, 1)) * s2
    da = da_f > 0.3
    nguong = float(np.percentile(canh[da], 94)) + 1e-3 if da.sum() > 50 else 1.0
    giu = np.clip(canh / nguong, 0, 1) ** 2         # 1 ở đường nét khối mạnh (sống mũi, viền hàm): giữ
    for c in range(3):
        k = lab[..., c]
        G1, G2, G3 = _g(k, s1), _g(k, s2), _g(k, s3)
        D0, D1, D2 = k - G1, G1 - G2, G2 - G3
        if c == 0:
            # gồ ghề nhỏ: NÉN biên độ (nốt sần, rỗ, mụn ẩn – biên độ lớn) thay vì xoá đều -> giữ lớp hạt da tự nhiên
            v = np.abs(D1[da]) if da.sum() > 50 else np.abs(D1).ravel()
            tau = max(0.15, float(np.median(v)) * 1.4826 * (2.6 - 1.6 * muc))
            nen1 = tau * np.tanh(D1 / tau)
            d1 = D1 + (nen1 - D1) * (1 - 0.6 * giu)
            d1 = d1 * (1 - 0.1 * muc)
            # loang lổ: GỌT biên độ nhỏ (mảng sạm, ửng nhẹ) – giữ bóng khối thật (biên độ lớn: dưới mắt, cạnh mũi, gò má)
            v2 = np.abs(D2[da]) if da.sum() > 50 else np.abs(D2).ravel()
            tau2 = max(0.2, float(np.median(v2)) * 1.4826 * (0.5 + 0.9 * muc))
            d2 = D2 - tau2 * np.tanh(D2 / tau2) * (1 - 0.8 * giu)
            d0 = D0 if giu_d0 else D0 * (0.6 + 0.6 * giu_van)
            moi = G3 + d2 + d1 + d0
        else:                                       # màu: đều màu, bớt mảng ửng đỏ / sạm (giữ màu trung bình)
            moi = G3 + D2 * (1 - 0.8 * muc) + D1 * (1 - 0.6 * muc) + D0
        out[..., c] = k + (moi - k) * da_f
    return out


def lap_ngoai_da(lab, da, fw):
    """Thay điểm ảnh NGOÀI da (lỗ mũi, mắt, gọng kính, tóc, nền) bằng màu da lân cận (tích chập chuẩn hoá) – để các
    phép làm mờ / hình thái không kéo chi tiết tối ngoài da vào: tránh viền sáng quanh cánh mũi, vệt quanh gọng kính."""
    m = da.astype(np.float32)
    out = lab.copy()
    for s in (fw / 40, fw / 12):
        den = _g(m, s)
        for c in range(lab.shape[2]):
            num = _g(lab[..., c] * m, s)
            v = num / np.maximum(den, 1e-4)
            out[..., c] = np.where(m > 0.5, lab[..., c], np.where(den > 0.02, v, out[..., c]))
        m = np.maximum(m, (den > 0.02).astype(np.float32))
    return out


def bao_ve_net(L, da_f, fw):
    """Bỏ khỏi vùng làm da các đường nét mạnh lọt trong mặt nạ da: gọng kính, cánh mũi, lỗ mũi, sợi tóc rủ, viền
    trang sức. Đó là cạnh rất gắt (gradient thuộc 1.5% cao nhất trong da), nếp nhăn / mụn mềm hơn nhiều nên vẫn được xử lý."""
    gm = np.hypot(*(cv2.Sobel(_g(L, max(0.8, fw / 450)), cv2.CV_32F, *d) for d in ((1, 0), (0, 1))))
    da = da_f > 0.5
    if da.sum() < 100:
        return da_f
    nguong = float(np.percentile(gm[da], 98.5))
    net = (gm > nguong).astype(np.uint8)
    net = cv2.morphologyEx(net, cv2.MORPH_OPEN, _ellipse(2))
    vung = _g(cv2.dilate(net, _ellipse(max(3, fw / 120))).astype(np.float32), max(0.8, fw / 300))
    return da_f * (1 - np.clip(vung, 0, 1))


CO_LAM = 520          # xử lý các tầng thô ở cỡ mặt ~520 px (nhanh, kết quả như nhau vì các tầng này mượt)


def lam_dep(bgr, da_f, fw, mun=0.0, nhan=0.0, min_=0.0, giu_van=0.55, thong_ke=None):
    """bgr: ảnh vùng mặt (uint8). Trả uint8. Các mức 0..1."""
    if not (mun or nhan or min_):
        return bgr
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    # chỉ lòng vùng da: mặt nạ da mặt được làm mềm rộng nên lan cả vào chân mi, kẻ mắt, viền môi -> làm mịn ở đó làm
    # nhạt mắt (đo S52 P1410195: độ tối mắt 8.2 -> 9.8). Lấy phần chắc chắn là da, co vào một chút rồi làm mềm lại.
    loi = cv2.erode((da_f > 0.8).astype(np.uint8), _ellipse(max(3, fw / 70)))
    da_f = np.minimum(da_f.astype(np.float32), _g(loi.astype(np.float32), max(1.0, fw / 120)))
    da_f = bao_ve_net(lab[..., 0], da_f, fw)
    H, W = da_f.shape
    k = min(1.0, CO_LAM / max(1.0, fw))
    if k < 1:
        sz = (max(8, int(W * k)), max(8, int(H * k)))
        nho = cv2.resize(lab, sz, interpolation=cv2.INTER_AREA)
        da_n = cv2.resize(da_f, sz, interpolation=cv2.INTER_AREA)
    else:
        nho, da_n = lab, da_f
    fwn = fw * k
    that = nho
    nho = lap_ngoai_da(nho, da_n > 0.5, fwn)        # tính trên ảnh đã lấp phần ngoài da
    vao = nho.copy()
    mun_mk = None
    if mun:
        nho, so = xoa_mun(nho, da_n, fwn, mun)
        nho = nho.astype(np.float32)
        mun_mk = tim_mun(vao, da_n > 0.5, fwn, mun) if k < 1 else None
        if thong_ke is not None:
            thong_ke["mun"] = thong_ke.get("mun", 0) + so
    if nhan:
        nho, tl = xoa_nep_nhan(nho, da_n, fwn, nhan)
        nho = nho.astype(np.float32)
        if thong_ke is not None:
            thong_ke["nhan"] = tl
    if min_:
        nho = min_da(nho, da_n, fwn, min_, giu_van, giu_d0=k < 1).astype(np.float32)
    doi = (nho - vao) * np.clip(da_n * 1.15, 0, 1)[..., None] ** 2    # chỉ đổi trong da (mép mặt nạ đổi rất ít)
    nho = that + doi
    vao = that
    if k < 1:
        out = lab + cv2.resize(nho - vao, (W, H), interpolation=cv2.INTER_CUBIC)
        # tầng vân (lỗ chân lông) ở độ phân giải gốc: giữ theo "giữ vân da", giảm trong chỗ vá mụn
        L = lab[..., 0]
        D0 = L - _g(L, max(0.7, fw / 320))
        he = np.full_like(L, 1.0)
        loi = da_f ** 3                             # chỉ lòng vùng da: không đụng chân mi, kẻ mắt, viền mày ở mép mặt nạ
        if min_:
            he = he + (0.6 + 0.6 * giu_van - 1.0) * min(1.0, min_ * 1.5) * loi
        if mun_mk is not None and mun_mk.any():
            m = _g(cv2.resize(mun_mk.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR), max(0.8, fw / 250))
            he = he - 0.6 * m * loi
        out[..., 0] += (he - 1.0) * D0
        lab = out
    else:
        lab = nho
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255 + 0.5, 0, 255).astype(np.uint8)


# ============================================================================================================
# KIỂU EVOTO (đo trên 21 cặp mặt S52: ảnh EVOTO chưa chỉnh -> áp cài sẵn da, căn khớp từng điểm ảnh):
#   da mặt: hạt rất mịn (nhiễu) x0.82 – LỌC NHIỄU, KHÔNG làm mờ cấu trúc (gồ ghề x1.02, loang x1.02, đỏ loang x0.96);
#   xoá từng nốt mụn / nốt ruồi nhỏ / hạt sần;
#   TĂNG NÉT có chọn lọc (tầng chi tiết vừa): mắt x1.32, viền mắt + mi x1.19, mày x1.12, môi x1.13, mũi x1.10, tóc x1.06.
# Vùng lấy từ phân vùng khuôn mặt 19 lớp -> không bao giờ xoá nhầm kẻ mắt, chân mi, mày, viền môi.
# ============================================================================================================
TANG_NET = {            # vùng: (hệ số tầng vừa, hệ số tầng mịn, hệ số tầng loang) – 1 = giữ nguyên
    "mat": (1.32, 1.15, 1.23), "vien_mat": (1.16, 1.0, 1.10), "may": (1.12, 0.95, 1.07), "moi": (1.13, 0.91, 1.09),
    "mui": (1.10, 0.95, 1.02), "toc": (1.06, 0.88, 1.07)}
BU_NET = 1.7            # hệ số bù (tăng nét đo lại sau khi áp; chỉnh để khớp EVOTO)
HE_NHIEU = 0.6          # độ mạnh khử nhiễu so với nhiễu đo được của chính mặt đó


def _loc_nhieu_da(bgr, m, muc):
    """Khử nhiễu giữ vân (non-local means: lỗ chân lông lặp lại được giữ, hạt nhiễu ngẫu nhiên bị xoá) + khử nhiễu màu
    mạnh. Chỉ trong vùng da m (0..1). muc 0..1."""
    ys, xs = np.nonzero(m > 0.05)
    if len(xs) < 50:
        return bgr
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    o = bgr[y0:y1, x0:x1]
    L = cv2.cvtColor(o, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
    hp = L - cv2.GaussianBlur(L, (0, 0), 1.0)
    mm = m[y0:y1, x0:x1] > 0.5
    sig = float(np.median(np.abs(hp[mm])) * 1.4826) if mm.sum() > 50 else 2.0
    h_L = float(np.clip(sig * HE_NHIEU * (0.6 + 0.8 * muc), 1.0, 12))
    h_C = float(np.clip(sig * (2.0 + 3.0 * muc), 2.5, 18))
    d = cv2.fastNlMeansDenoisingColored(o, None, h_L, h_C, 5, 13)
    out = bgr.copy().astype(np.float32)
    a = np.clip(m[y0:y1, x0:x1], 0, 1)[..., None]
    out[y0:y1, x0:x1] = o * (1 - a) + d.astype(np.float32) * a
    return out


def _tang_net(lab, vung, fw, muc):
    """Tăng nét theo vùng (mắt, viền mắt, mày, môi, mũi, tóc) đúng mức EVOTO; muc 0..1 (1 = như EVOTO)."""
    L = lab[..., 0]
    s1, s2, s3 = max(0.6, fw / 320), max(1.2, fw / 70), max(3.0, fw / 16)
    G1, G2, G3 = _g(L, s1), _g(L, s2), _g(L, s3)
    D0, D1, D2 = L - G1, G1 - G2, G2 - G3
    them = np.zeros_like(L)
    for ten, (k1, k0, k2) in TANG_NET.items():
        m = vung.get(ten)
        if m is None or not np.any(m):
            continue
        mf = _g(m.astype(np.float32), max(0.8, fw / 200))
        them += mf * ((k1 - 1) * D1 + (k0 - 1) * D0 + (k2 - 1) * D2) * muc * BU_NET
    lab[..., 0] = L + them
    return lab


def lam_dep_evoto(bgr, vung, fw, nhieu=0.0, mun=0.0, net=0.0, thong_ke=None):
    """Làm da + đường nét kiểu EVOTO cho vùng mặt.
    bgr: ảnh vùng mặt uint8; vung: dict mặt nạ bool cùng cỡ – "da" (da mặt + mũi), "mui", "mat", "vien_mat", "may",
    "moi", "toc", "dac_diem" (mắt, mày, môi, miệng, kính, tóc – không bao giờ xoá mụn ở đó). Các mức 0..1."""
    if not (nhieu or mun or net):
        return bgr
    da = vung["da"].astype(np.float32)
    ke = vung.get("dac_diem")
    if ke is not None and np.any(ke):                 # chừa xa đường nét một khoảng an toàn
        xa = cv2.dilate(ke.astype(np.uint8), _ellipse(max(3, fw / 30))) > 0
        da = da * (~xa)
    da_m = _g(cv2.erode((da > 0.5).astype(np.uint8), _ellipse(max(3, fw / 80))).astype(np.float32), max(0.8, fw / 250))
    out = bgr
    if mun:
        lab = cv2.cvtColor(out.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        k = min(1.0, CO_LAM / max(1.0, fw))
        if k < 1:
            H, W = da_m.shape
            sz = (max(8, int(W * k)), max(8, int(H * k)))
            nho = cv2.resize(lab, sz, interpolation=cv2.INTER_AREA)
            dn = cv2.resize(da_m, sz, interpolation=cv2.INTER_AREA)
            nho2 = lap_ngoai_da(nho, dn > 0.5, fw * k)
            moi, so = xoa_mun(nho2, dn, fw * k, mun)
            doi = cv2.resize((moi - nho2) * (dn > 0.5)[..., None], (W, H), interpolation=cv2.INTER_CUBIC)
            lab = lab + doi * (da_m > 0.3)[..., None]
        else:
            moi, so = xoa_mun(lap_ngoai_da(lab, da_m > 0.5, fw), da_m, fw, mun)
            lab = lab + (moi - lap_ngoai_da(lab, da_m > 0.5, fw)) * (da_m > 0.3)[..., None]
        if thong_ke is not None:
            thong_ke["mun"] = thong_ke.get("mun", 0) + so
        out = np.clip(cv2.cvtColor(lab.astype(np.float32), cv2.COLOR_LAB2BGR) * 255 + 0.5, 0, 255).astype(np.uint8)
    if nhieu:
        vung_nhieu = np.clip(vung["da"].astype(np.float32) * 1.0, 0, 1)
        vung_nhieu = _g(vung_nhieu, max(0.8, fw / 300))
        out = np.clip(_loc_nhieu_da(out, vung_nhieu, nhieu) + 0.5, 0, 255).astype(np.uint8)
    if net:
        lab = cv2.cvtColor(out.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        lab = _tang_net(lab, vung, fw, net)
        out = np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255 + 0.5, 0, 255).astype(np.uint8)
    return out


# ============================================================================================================
# KIỂU EVOTO – ĐƯỜNG CONG THEO BIÊN ĐỘ (đo trên 21 cặp mặt S52, căn khớp từng điểm ảnh). EVOTO không làm mờ đều:
# trong mỗi tầng chi tiết, biên độ NHỎ (nhiễu, gồ ghề, loang nhẹ) bị giảm, biên độ LỚN (lỗ chân lông rõ, đường nét)
# được giữ / tăng -> da vừa mịn vừa sắc. Mắt, mi, mày, môi được tăng nét ở mọi biên độ.
# DUONG_CONG[vùng][tầng] = hệ số nhân theo phân vị biên độ (P_BIEN_DO) trong chính vùng đó của khuôn mặt đang chỉnh.
# ============================================================================================================
TANG_DAC_DIEM = 1.8     # bù cho vùng đường nét (mặt nạ làm mềm mép làm giảm tác dụng đo được)
P_BIEN_DO = [10, 25, 50, 75, 90, 97, 99.5]
DUONG_CONG = {
 "da": {
  "min": [
   0.76,
   0.702,
   0.665,
   0.667,
   0.704,
   0.764,
   0.915
  ],
  "vua": [
   0.705,
   0.711,
   0.736,
   0.748,
   0.887,
   1.004,
   1.1
  ],
  "loang": [
   0.891,
   0.981,
   1.0,
   1.04,
   1.047,
   1.024,
   1.05
  ]
 },
 "mui": {
  "min": [
   0.727,
   0.671,
   0.673,
   0.697,
   0.719,
   0.821,
   0.94
  ],
  "vua": [
   0.875,
   0.83,
   0.834,
   0.901,
   0.996,
   1.048,
   1.139
  ],
  "loang": [
   0.981,
   1.006,
   0.985,
   0.992,
   0.992,
   1.046,
   1.062
  ]
 },
 "mat": {
  "min": [
   0.987,
   0.971,
   1.103,
   1.156,
   1.213,
   1.195,
   1.133
  ],
  "vua": [
   1.331,
   1.339,
   1.266,
   1.344,
   1.28,
   1.288,
   1.295
  ],
  "loang": [
   1.009,
   1.014,
   1.026,
   1.078,
   1.092,
   1.106,
   1.112
  ]
 },
 "vien_mat": {
  "min": [
   0.925,
   0.938,
   1.011,
   1.006,
   1.03,
   1.029,
   1.047
  ],
  "vua": [
   1.127,
   1.141,
   1.152,
   1.174,
   1.192,
   1.22,
   1.197
  ],
  "loang": [
   1.002,
   1.032,
   1.055,
   1.083,
   1.123,
   1.134,
   1.134
  ]
 },
 "may": {
  "min": [
   0.824,
   0.867,
   0.908,
   0.925,
   0.97,
   0.978,
   0.978
  ],
  "vua": [
   1.003,
   1.066,
   1.116,
   1.092,
   1.111,
   1.122,
   1.11
  ],
  "loang": [
   1.024,
   1.033,
   1.053,
   1.082,
   1.028,
   1.044,
   1.066
  ]
 },
 "moi": {
  "min": [
   0.783,
   0.778,
   0.789,
   0.843,
   0.898,
   0.942,
   0.979
  ],
  "vua": [
   1.151,
   1.125,
   1.113,
   1.118,
   1.117,
   1.144,
   1.177
  ],
  "loang": [
   1.077,
   1.117,
   1.086,
   1.089,
   1.091,
   1.083,
   1.102
  ]
 },
 "toc": {
  "min": [
   0.74,
   0.811,
   0.837,
   0.864,
   0.887,
   0.878,
   0.878
  ],
  "vua": [
   1.065,
   1.071,
   1.102,
   1.111,
   1.086,
   1.053,
   1.038
  ],
  "loang": [
   1.097,
   1.125,
   1.124,
   1.11,
   1.067,
   1.029,
   1.003
  ]
 }
}


def _he_so_theo_phan_vi(v, m, duong):
    """Hệ số nhân cho từng điểm theo phân vị biên độ |v| trong vùng m (phân bố của chính mặt này). Nội suy thẳng theo
    biên độ giữa các mốc phân vị (nhanh: không tra phân vị cho từng điểm)."""
    a = np.abs(v[m])
    if a.size < 50:
        return None
    moc = np.percentile(a[:: max(1, a.size // 20000)], [0.0] + list(P_BIEN_DO) + [100.0])
    moc = np.maximum.accumulate(moc + np.arange(len(moc)) * 1e-6)
    fp = [duong[0]] + list(duong) + [1.0 if duong[-1] < 1 else duong[-1]]
    return np.interp(np.abs(v), moc, fp).astype(np.float32)


def lam_dep_evoto2(bgr, vung, fw, muc=1.0, mun=0.0, thong_ke=None):
    """Da + đường nét kiểu EVOTO: xoá nốt (mun 0..1) rồi áp đường cong biên độ theo vùng & tầng (muc 0..1, 1 = như EVOTO).
    vung: dict mặt nạ bool – "da" (da mặt + mũi), "mat", "vien_mat", "may", "moi", "toc", "dac_diem"."""
    if not (muc or mun):
        return bgr
    out = bgr
    if mun:
        out = lam_dep_evoto(out, vung, fw, 0.0, mun, 0.0, thong_ke)
    if not muc:
        return out
    lab = cv2.cvtColor(out.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L = lab[..., 0]
    s1, s2, s3 = max(0.6, fw / 320), max(1.2, fw / 70), max(3.0, fw / 16)
    G1, G2, G3 = _g(L, s1), _g(L, s2), _g(L, s3)
    tang = {"min": L - G1, "vua": G1 - G2, "loang": G2 - G3}
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(fw * 0.05)) | 1,) * 2)
    V = {}
    for ten in ("da", "mui", "mat", "vien_mat", "may", "moi", "toc"):
        m = vung.get(ten)
        if m is not None and np.any(m):
            V[ten] = m.astype(bool)
    if "da" in V and "mui" in V:
        V["da"] = V["da"] & ~V["mui"]                  # mũi có đường cong riêng (giữ khối, nét viền mũi)
    tong_w = np.zeros_like(L)
    W = {}
    for ten, m in V.items():
        W[ten] = _g(m.astype(np.float32), max(0.8, fw / 220))
        tong_w += W[ten]
    chuan = np.maximum(tong_w, 1.0)
    moi_L = G3.copy()
    khung = {}
    for ten, w_ in W.items():                           # chỉ tính trong khung bao của từng vùng
        ys, xs = np.nonzero(w_ > 1e-3)
        khung[ten] = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1) if len(xs) else None
    for b, D in tang.items():
        he = np.clip(1 - tong_w, 0, 1)                  # ngoài các vùng: giữ nguyên
        for ten, m in V.items():
            duong = DUONG_CONG.get(ten, {}).get(b)
            if duong is None or khung[ten] is None:
                continue
            y0, y1, x0, x1 = khung[ten]
            g = _he_so_theo_phan_vi(D[y0:y1, x0:x1], m[y0:y1, x0:x1], duong)
            if g is None:
                continue
            bu = TANG_DAC_DIEM if ten in ("mat", "vien_mat", "may", "moi") else 1.5 if ten == "mui" else 0.8 if ten == "da" else 1.0
            he[y0:y1, x0:x1] += W[ten][y0:y1, x0:x1] / chuan[y0:y1, x0:x1] * (1 + (g - 1) * muc * bu)
        moi_L += D * he
    lab[..., 0] = moi_L
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255 + 0.5, 0, 255).astype(np.uint8)
