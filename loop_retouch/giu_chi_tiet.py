#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
giu_chi_tiet.py – GIỮ CHI TIẾT VÙNG CHÁY & VÙNG TỐI sau khi áp màu (cài sẵn, màu học, Màu AI…).

Màu áp lên thường đẩy áo trắng, trần đèn, mặt cô dâu tới trắng xoá (255) và vùng tối tới đen kịt: mất chi tiết.
Nguyên tắc (giống Highlights / Shadows của Lightroom, làm sau bước màu):
  - Vùng sáng: nền độ sáng (đã làm mờ) được "uốn vai" mềm từ ngưỡng gối trở lên -> vẫn là vùng sáng nhất ảnh, hài hoà
    với tổng thể, nhưng không chạm trắng xoá. Kênh màu sắp chạm 255 (váy đỏ, món ăn cam) được hạ nhẹ độ sáng.
  - Vùng tối: nâng nhẹ chân đen (không làm xám cả ảnh).
  - Chi tiết (vân vải, tóc, đèn chùm): ở vùng cháy, lấy lại chi tiết của ẢNH GỐC nếu ảnh ra đã bị mất.
Chỉ chỉnh kênh độ sáng L*; màu (a*, b*) giữ nguyên. Ngoài vùng sáng / tối ảnh không đổi.
Nhanh: vùng cần chỉnh tính trên ảnh thu nhỏ 1/4 (mặt nạ vốn đã làm mờ), ảnh không có vùng cháy / tối thì bỏ qua,
độ phân giải đầy đủ chỉ tính trong khung chứa vùng đó.
"""
import cv2
import numpy as np

THANH = [("giu_sang", 0), ("giu_toi", 0)]


def _muot(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ty_le_chay(bgr):
    """(% điểm ảnh cháy trắng, % đen kịt) – để báo cáo / kiểm tra."""
    x = bgr[::2, ::2]
    return float((x.max(2) >= 254).mean() * 100), float((x.max(2) <= 2).mean() * 100)


def _L(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)


def _vung(nen, kenh, s_sang, s_toi):
    """Mức chỉnh (0..1) theo nền độ sáng + kênh màu sắp chạm 255."""
    v = np.zeros_like(nen)
    if s_sang > 0:
        goi = 100 - 16 * s_sang
        v = np.maximum(v, np.maximum(_muot(nen, goi - 4, goi + 4), kenh) * s_sang)
    if s_toi > 0:
        goi_t = 4 + 8 * s_toi
        v = np.maximum(v, (1 - _muot(nen, goi_t * 0.5, goi_t * 1.5)) * s_toi)
    return v


def giu(goc, out, s_sang, s_toi, chi_cho_sang_them=False):
    """goc: ảnh trước bước màu, out: ảnh sau bước màu (BGR uint8, cùng cỡ). s_*: 0..1.
    chi_cho_sang_them: chỉ đụng chỗ out sáng hơn goc (lượt sau bước da – vùng sáng đã giữ ở bước màu không bị hạ 2 lần)."""
    if (s_sang <= 0 and s_toi <= 0) or goc.shape != out.shape:
        return out
    H, W = out.shape[:2]
    sg = max(1.5, max(H, W) / 1000)
    # 1. vùng cần chỉnh – trên ảnh thu nhỏ
    r = 4 if min(H, W) >= 400 else 1
    nho = cv2.resize(out, (W // r, H // r), interpolation=cv2.INTER_AREA) if r > 1 else out
    nen_n = cv2.GaussianBlur(_L(nho)[..., 0], (0, 0), max(0.6, sg / r))
    kenh_n = _muot(cv2.GaussianBlur(nho.max(2).astype(np.float32) / 255, (0, 0), max(0.6, sg / r)), 0.955, 1.0) \
        if s_sang > 0 else np.zeros_like(nen_n)
    v = _vung(nen_n, kenh_n, s_sang, s_toi)
    if chi_cho_sang_them:
        gn = cv2.resize(goc, (W // r, H // r), interpolation=cv2.INTER_AREA) if r > 1 else goc
        v = v * _muot(cv2.GaussianBlur(_L(nho)[..., 0] - _L(gn)[..., 0], (0, 0), max(0.6, sg / r)), 0.5, 3.0)
    v = cv2.GaussianBlur(v, (0, 0), max(0.8, sg * 2 / r))
    ys, xs = np.nonzero(v > 0.004)
    if not len(ys):
        return out
    m = int(8 * sg / r) + 2                                    # khung chứa vùng cần chỉnh (+ lề cho làm mờ)
    y0, y1 = max(0, ys.min() - m) * r, min(H // r, ys.max() + m + 1) * r
    x0, x1 = max(0, xs.min() - m) * r, min(W // r, xs.max() + m + 1) * r
    y1, x1 = (H if y1 >= (H // r) * r else y1), (W if x1 >= (W // r) * r else x1)
    # 2. độ phân giải đầy đủ trong khung
    o, g = out[y0:y1, x0:x1], goc[y0:y1, x0:x1]
    lo = _L(o)
    L, Li = lo[..., 0], _L(g)[..., 0]
    nen = cv2.GaussianBlur(L, (0, 0), sg)
    ct_ra = L - nen
    ct_goc = Li - cv2.GaussianBlur(Li, (0, 0), sg)
    ct = np.where(np.abs(ct_goc) > np.abs(ct_ra), ct_goc, ct_ra)     # chi tiết đã mất ở ảnh ra -> lấy lại từ ảnh gốc
    hh, ww = L.shape
    phong = (lambda a: cv2.resize(a[y0 // r:y0 // r + -(-hh // r), x0 // r:x0 // r + -(-ww // r)], (ww, hh),
                                  interpolation=cv2.INTER_LINEAR)) if r > 1 else (lambda a: a[y0:y1, x0:x1])
    moi = nen.copy()
    if s_sang > 0:
        goi = 100 - 16 * s_sang                                         # gối: 84 ở mức 100 %
        tren = nen > goi
        moi[tren] = goi + (100 - goi) * 0.97 * np.tanh((nen[tren] - goi) / (100 - goi))
        moi -= phong(kenh_n) * 4 * s_sang * (nen <= goi)                # kênh màu sắp chạm 255: hạ nhẹ
    if s_toi > 0:
        goi_t = 4 + 8 * s_toi                                           # chân đen: 12 ở mức 100 %
        duoi = nen < goi_t
        moi[duoi] = nen[duoi] + 0.25 * s_toi * (goi_t - nen[duoi]) ** 2 / goi_t
    vv = phong(v)
    Lm = np.clip(L * (1 - vv) + (moi + ct) * vv, 0, 100)
    # vùng cháy hạ xuống mà không còn màu (a*, b* ~ 0) sẽ thành mảng xám: mượn sắc độ của vùng còn màu xung quanh
    ha = L - Lm
    if s_sang > 0 and ha.max() > 2:
        a, b = lo[..., 1], lo[..., 2]
        sac = np.hypot(a, b)
        co = (sac > 5).astype(np.float32)
        sgm = sg * 15
        # màu lân cận rất mượt (σ ~ 90 px ở ảnh 24 MP): tính trên ảnh 1/4 rồi phóng lại – kết quả như nhau, nhanh ~10 lần
        q = 4 if min(hh, ww) >= 64 else 1
        nho_ = lambda z: cv2.resize(z, (max(1, ww // q), max(1, hh // q)), interpolation=cv2.INTER_AREA) if q > 1 else z
        to_ = lambda z: cv2.resize(z, (ww, hh), interpolation=cv2.INTER_LINEAR) if q > 1 else z
        con, an, bn = nho_(co), nho_(a * co), nho_(b * co)
        wtn = cv2.GaussianBlur(con, (0, 0), sgm / q) + 1e-4
        wt = to_(wtn)
        am, bm = to_(cv2.GaussianBlur(an, (0, 0), sgm / q) / wtn), to_(cv2.GaussianBlur(bn, (0, 0), sgm / q) / wtn)
        k = np.clip(ha / 8, 0, 1) * np.clip((6 - sac) / 4, 0, 1) * np.clip(wt / 0.08, 0, 1) * 0.8
        lo[..., 1] = a + (am - a) * k
        lo[..., 2] = b + (bm - b) * k
    lo[..., 0] = Lm
    kq = out.copy()
    kq[y0:y1, x0:x1] = (np.clip(cv2.cvtColor(lo, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
    return kq
