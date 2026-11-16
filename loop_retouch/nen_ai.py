#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nen_ai.py – PHÔNG NỀN kiểu Evoto cho Loop Retouch (chạy hoàn toàn trên máy, không tải mô hình mới).

Mặt nạ người lấy từ Apple Vision (mat_na_ai, đã chia từng người qua lop_chinh._mat_na_nguoi) rồi làm sắc viền theo
ảnh (guided filter) để bám sợi tóc, voan. Phần còn lại là phông nền:

  1. LÀM SẠCH NỀN: xoá nếp nhăn, vết loang, mảng sáng tối lốm đốm trên phông studio (dải tần trung bình của độ sáng
     và màu), giữ chuyển sáng tối rộng của đèn và vân vải nhỏ;
  2. THAY NỀN: phủ màu trơn lên nền, viền người hoà theo mặt nạ mềm;
  3. GIỮ BÓNG: khi thay nền, bóng đổ của người trên phông / sàn được giữ lại (đo độ tối so với nền xung quanh).

Mọi thông số mặc định 0 -> trả lại đúng ảnh vào (cài sẵn cũ y hệt).
"""
import cv2
import numpy as np

THANH = [("nen_sach", 0), ("nen_thay", 0), ("nen_mau", 0), ("nen_bong", 60)]
KHOA = {k for k, _ in THANH}
MAU_MAC_DINH = 0xF2F2F2
BANG_MAU = [("Trắng studio", 0xF2F2F2), ("Xám nhạt", 0xC8C8C8), ("Xám đậm", 0x5A5A5A), ("Đen", 0x141414),
            ("Kem", 0xEFE6D6), ("Xanh hộ chiếu", 0x3D7CC9), ("Xanh nhạt", 0xBFD8EE), ("Hồng phấn", 0xF1D4D6)]
CANH_TINH = 1600          # mặt nạ và các lớp tần số thấp tính trên ảnh thu nhỏ cạnh dài này, rồi phóng lại
NGUONG_LOANG = 9.0        # độ lệch Lab (thang 8-bit) của mảng loang: dưới mức này coi là nếp nhăn / vết, xoá


def can_chinh(p):
    return bool(float(p.get("nen_sach", 0) or 0) or float(p.get("nen_thay", 0) or 0))


def _mau_bgr(ma):
    ma = int(ma or 0) or MAU_MAC_DINH
    return np.float32([ma & 255, (ma >> 8) & 255, (ma >> 16) & 255])


def mat_na_nguoi(img, mats, mat_na_nguoi_fn, tien_canh_fn, lam_sac_fn):
    """Mặt nạ người 0..1 cỡ ảnh (viền đã làm sắc), hoặc None khi không tách được người."""
    H, W = img.shape[:2]
    m = None
    if mats:
        try:
            m = mat_na_nguoi_fn(mats, W, H)
        except Exception:
            m = None
    if (m is None or m.max() <= 0) and tien_canh_fn is not None:
        t = tien_canh_fn(img)
        if t is not None:
            m = cv2.resize(t, (W, H), interpolation=cv2.INTER_LINEAR)
    if m is None or m.max() <= 0:
        return None
    s = min(1.0, CANH_TINH / max(H, W))
    nho = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
    mn = cv2.resize(m.astype(np.float32), (nho.shape[1], nho.shape[0]), interpolation=cv2.INTER_AREA)
    if lam_sac_fn is not None:
        mn = lam_sac_fn(mn, nho)
    return cv2.resize(mn, (W, H), interpolation=cv2.INTER_LINEAR).clip(0, 1).astype(np.float32)


def _mo(a, sigma, s):
    """Gaussian blur lớn tính trên bản thu nhỏ (nhanh với ảnh 24 MP), trả về cỡ gốc."""
    H, W = a.shape[:2]
    if s >= 1:
        return cv2.GaussianBlur(a, (0, 0), sigma)
    n = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(n, (0, 0), max(0.5, sigma * s)), (W, H), interpolation=cv2.INTER_LINEAR)


def _tb_trong(a, w, sigma, s):
    """Trung bình có trọng số w (chuẩn hoá): lấp vùng người bằng màu nền xung quanh, không để người lan vào."""
    tu = _mo(a * w[..., None] if a.ndim == 3 else a * w, sigma, s)
    mau = _mo(w, sigma, s)
    mau = np.maximum(mau, 1e-3)
    return tu / (mau[..., None] if a.ndim == 3 else mau)


def _gan_nguoi(nguoi, tam_xa, s):
    """1 sát người -> 0 ở khoảng cách 'tam_xa' px (đo khoảng cách thật, kể cả chỗ hẹp như bàn chân)."""
    H, W = nguoi.shape[:2]
    n = cv2.resize(nguoi, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else nguoi
    d = cv2.distanceTransform((n < 0.5).astype(np.uint8), cv2.DIST_L2, 5) / max(s, 1e-6)
    g = np.clip(1 - d / tam_xa, 0, 1).astype(np.float32)
    return cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR) if s < 1 else g


def ap(out, nguoi, p):
    """out BGR uint8, nguoi = mặt nạ người 0..1 (H, W). Trả ảnh mới (hoặc chính out nếu không có gì để làm)."""
    sach = float(p.get("nen_sach", 0) or 0) / 100
    thay = float(p.get("nen_thay", 0) or 0) / 100
    if (not sach and not thay) or nguoi is None:
        return out
    H, W = out.shape[:2]
    canh = max(H, W)
    s = min(1.0, CANH_TINH / canh)
    nen = 1.0 - nguoi
    nen_chac = np.clip((nen - 0.5) * 2, 0, 1)            # chỉ đo trên nền chắc chắn, tránh viền người
    lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB).astype(np.float32)
    kq = lab.copy()
    if sach:
        # dải tần: rộng (đèn, chuyển sáng) giữ; trung bình (nếp nhăn, vết loang) xoá; mịn (vân vải, hạt) giữ
        rong = _tb_trong(lab, nen_chac, canh * 0.06, s)
        trung = _tb_trong(lab, nen_chac, canh * 0.004, s)
        loang = trung - rong
        # nếp nhăn / vết loang trên phông có tương phản thấp; đồ trang trí, hoa, chữ tương phản cao -> giữ lại
        do = np.sqrt(loang[..., 0] ** 2 + loang[..., 1] ** 2 + loang[..., 2] ** 2)
        loang *= np.exp(-(do / NGUONG_LOANG) ** 2)[..., None]
        kq = lab - loang * (sach * nen)[..., None]
    if thay:
        mau = cv2.cvtColor(_mau_bgr(p.get("nen_mau"))[None, None] / 255, cv2.COLOR_BGR2LAB)[0, 0]
        mau = mau * np.float32([255 / 100, 1, 1]) + np.float32([0, 128, 128])     # về thang Lab 8-bit của OpenCV
        moi = np.empty_like(kq)
        moi[...] = mau
        bong = float(p.get("nen_bong", 0) or 0) / 100
        if bong:
            # bóng = độ tối của nền so với nền xung quanh (rộng); chỉ lấy phần tối hơn, bỏ phần sáng hơn
            L = lab[..., 0]
            L_rong = _tb_trong(L, nen_chac, canh * 0.08, s)
            L_vua = _mo(L, canh * 0.003, s)
            ti = np.clip(L_vua / np.maximum(L_rong, 1.0), 0.25, 1.0)
            # bóng đổ nằm sát người; chỗ tối ở xa (đồ trang trí, góc phòng) không phải bóng của người
            gan = _gan_nguoi(nguoi, canh * 0.06, s)
            # bóng chỉ làm tối, giữ gần nguyên màu nền; hoa, đồ trang trí lệch màu rõ -> không coi là bóng
            ab_vua = _mo(lab[..., 1:], canh * 0.003, s)
            ab_rong = _tb_trong(lab[..., 1:], nen_chac, canh * 0.08, s)
            lech = np.sqrt(((ab_vua - ab_rong) ** 2).sum(2))
            gan = gan * np.exp(-(lech / 6.0) ** 2)
            moi[..., 0] = mau[0] * (1 - bong * gan * (1 - ti))
        a = (thay * nen)[..., None]
        kq = kq * (1 - a) + moi * a
    moi_bgr = cv2.cvtColor(np.clip(kq, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    # vùng người chắc chắn giữ nguyên từng điểm ảnh (đổi Lab qua lại có sai số làm tròn)
    return np.where((nen > 0.002)[..., None], moi_bgr, out)
