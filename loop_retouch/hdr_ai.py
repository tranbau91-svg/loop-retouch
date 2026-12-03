#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hdr_ai.py – AI CÂN SÁNG CỤC BỘ (tone-map HDR giữ cạnh) cho Loop Retouch.

Vì sao cần: ảnh ngược sáng / nắng gắt (S52 P1463673, P1441909) trước đây được "AI tự chỉnh" xử lý bằng thanh Vùng tối
+40 và Giữ vùng sáng 75 trên TOÀN ẢNH -> cả ảnh xám, phẳng (mất tương phản cục bộ, áo trắng & mặt cùng bị kéo về giữa).

Cách làm (giống tone-map HDR của các phần mềm RAW, không phải làm mờ):
  1. Đổi sang ánh sáng tuyến tính, lấy độ chói Y, đưa về thang log2 (đơn vị "stop" như máy ảnh).
  2. Tách lớp ÁNH SÁNG (biến thiên chậm) bằng guided filter GIỮ CẠNH (cạnh người – nền không bị quầng sáng) và lớp
     CHI TIẾT (mọi thứ còn lại: vân da, vải, lá...).
  3. Nén lớp ánh sáng quanh trung tông: vùng tối được nâng nhiều, vùng sáng hạ ít (không làm xỉn ảnh); trung tông giữ
     nguyên -> độ sáng chung không đổi. Lớp chi tiết giữ nguyên, tăng nhẹ -> ảnh vẫn có chiều sâu.
  4. Nhân lại vào RGB theo tỉ lệ độ chói (giữ màu), nén vùng sáng mềm (không cháy).
"""
import cv2
import numpy as np


def _gf(I, p, r, eps):
    try:
        return cv2.ximgproc.guidedFilter(I, p, max(1, int(r)), float(eps))
    except Exception:                       # không có opencv-contrib: lọc song phương (chậm hơn, kém hơn một chút)
        return cv2.bilateralFilter(p, 0, float(np.sqrt(eps)) * 3, max(1.0, r / 2))


def can_sang(bgr, muc, tang_chi_tiet=0.15):
    """bgr uint8 -> uint8. muc 0..1 (1 = nén dải sáng mạnh, như ảnh HDR tự nhiên)."""
    if muc <= 0:
        return bgr
    f = bgr.astype(np.float32) / 255.0
    lin = f ** 2.2
    Y = lin[..., 0] * 0.0722 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.2126
    l = np.log2(Y + 1e-4)
    H, W = l.shape
    # lớp ánh sáng: tính ở cỡ ~1400 px (nhanh, đủ mượt), rồi nâng lại bằng guided filter theo ảnh gốc (giữ cạnh sắc)
    k = min(1.0, 1400.0 / max(H, W))
    nho = cv2.resize(l, (max(8, int(W * k)), max(8, int(H * k))), interpolation=cv2.INTER_AREA) if k < 1 else l
    r = max(nho.shape) / 40.0
    nen_nho = _gf(nho, nho, r, 0.12)
    if k < 1:
        nen = cv2.resize(nen_nho, (W, H), interpolation=cv2.INTER_LINEAR)
        nen = _gf(l, nen, max(2, int(3 / k)), 0.04)        # khớp lại cạnh ở độ phân giải gốc
    else:
        nen = nen_nho
    chi_tiet = l - nen
    giua = float(np.percentile(nen[::4, ::4], 55))
    # nén bất đối xứng: dưới trung tông nâng mạnh (ngược sáng, mặt trong bóng), trên trung tông hạ nhẹ
    duoi = nen < giua
    k_duoi, k_tren = 1.0 - 0.55 * muc, 1.0 - 0.08 * muc      # trắng vẫn là trắng: vùng sáng chỉ hạ rất nhẹ
    nen2 = np.where(duoi, giua + (nen - giua) * k_duoi, giua + (nen - giua) * k_tren)
    # chân đen giữ nguyên (không nâng màu đen thành xám): nâng giảm dần dưới ~ -7.5 stop
    giu_den = np.clip((nen - (-9.0)) / 2.5, 0, 1)
    nen2 = nen + (nen2 - nen) * giu_den
    l2 = nen2 + chi_tiet * (1.0 + tang_chi_tiet * muc)
    ti_le = np.exp2(l2 - l)
    lin2 = lin * ti_le[..., None]
    # nén vùng sáng mềm (vai) thay vì cắt
    goi = 0.88
    tren = lin2 > goi
    if tren.any():
        x = lin2[tren] - goi
        lin2[tren] = goi + (1 - goi) * (1 - np.exp(-x / (1 - goi)))
    return np.clip(np.clip(lin2, 0, 1) ** (1 / 2.2) * 255 + 0.5, 0, 255).astype(np.uint8)
