#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trang_diem.py – BỘ TRANG ĐIỂM (má hồng, son môi, phấn mắt, kẻ mày) với màu tuỳ chọn, theo từng nhóm người.

Mô phỏng cách chuyên gia trang điểm làm: lớp màu mỏng, trong, tán mềm – không phải tô màu phẳng.
  - Màu áp trong không gian Lab: kéo SẮC (a*, b*) về màu đã chọn, độ sáng chỉ dịch nhẹ (son đậm, phấn mắt tối thì
    dịch nhiều hơn) và GIỮ vân da / vân môi (chỉ dịch trung bình, không làm phẳng).
  - Vị trí theo 468 điểm mặt: má hồng theo 3 kiểu tán (tròn trên gò má / nâng chéo lên thái dương / ngang dưới mắt kiểu
    Hàn), son theo viền môi trừ lòng miệng (răng không bị tô), phấn mắt trên mí đến nửa đường lông mày có đuôi kéo
    ra ngoài, kẻ mày lấp chỗ thưa trong dáng mày.
  - Son: độ bóng (gloss) tăng điểm sáng theo vân môi, kéo âm = lì (matte).
  - Chỉ trên da mặt của người đó (mặt nạ da mặt) -> không loang ra tóc, nền, mặt người đứng cạnh.
Màu lưu dạng số 0xRRGGBB; 0 = màu mặc định của mục đó.
"""
import cv2
import numpy as np

THANH = [("ma_hong", 0), ("ma_hong_mau", 0), ("ma_hong_kieu", 0),
         ("son", 0), ("son_mau", 0), ("son_bong", 0),
         ("mat_phan", 0), ("mat_phan_mau", 0), ("may_dam", 0)]
KHONG_NHAN = {"ma_hong_mau", "ma_hong_kieu", "son_mau", "mat_phan_mau"}
MAC_DINH_MAU = {"ma_hong_mau": 0xF08C84, "son_mau": 0xC23B55, "mat_phan_mau": 0xA0705C}
KIEU_MA = ["Tròn gò má", "Nâng chéo", "Ngang dưới mắt"]
# bảng màu gợi ý (tên, mã) – giống bảng màu chuyên gia hay dùng cho cô dâu / tiệc
BANG_MAU = {
    "son_mau": [("Đỏ hồng", 0xC23B55), ("Đỏ cổ điển", 0xB0182C), ("Cam đất", 0xC4573A), ("Hồng đào", 0xE07A7F),
                ("Nude", 0xB97A6E), ("Đỏ rượu", 0x7E1F33), ("Hồng san hô", 0xF06A5E), ("Cam cháy", 0xD9542A)],
    "ma_hong_mau": [("Hồng đào", 0xF08C84), ("Cam san hô", 0xF4967A), ("Hồng phấn", 0xF2A0B0), ("Hồng đất", 0xC9806E),
                    ("Mận nhạt", 0xC0708A), ("Cam mơ", 0xF5A86E)],
    "mat_phan_mau": [("Nâu đất", 0xA0705C), ("Đồng", 0xB4683C), ("Hồng khói", 0xB07A84), ("Champagne", 0xD9B98C),
                     ("Nâu khói", 0x6E5246), ("Tím mận", 0x7C4A66), ("Cam cháy", 0xC9663C)],
}
MAT_TREN_T = [33, 246, 161, 160, 159, 158, 157, 173, 133]       # mí trên, đuôi -> đầu mắt
MAT_TREN_P = [263, 466, 388, 387, 386, 385, 384, 398, 362]
MAY_DUOI_T = [46, 53, 52, 65, 55]                                # mép dưới lông mày, đuôi -> đầu
MAY_DUOI_P = [276, 283, 282, 295, 285]
MAY_T = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
MAY_P = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
MAT_T = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
MAT_P = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
MOI_NGOAI = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
MOI_TRONG = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
         148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]


def mau_lab(ma, khoa):
    """0xRRGGBB (0 = mặc định) -> Lab (L 0..100)."""
    ma = int(ma or 0) or MAC_DINH_MAU[khoa]
    rgb = np.array([[[(ma >> 16) & 255, (ma >> 8) & 255, ma & 255]]], np.float32) / 255
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[0, 0]


def can_chinh(q):
    return any(q.get(k, 0) for k in ("ma_hong", "son", "mat_phan", "may_dam"))


def _poly(mk, pts, v=1.0):
    cv2.fillPoly(mk, [np.round(pts).astype(np.int32)], v)


def _elip(h, w, c, truc, s1, s2):
    """Chuông Gauss elip: tâm c, trục chính theo véc-tơ 'truc', độ rộng s1 (dọc trục) / s2 (ngang trục)."""
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    t = truc / (np.linalg.norm(truc) + 1e-6)
    dx, dy = X - c[0], Y - c[1]
    a, b = dx * t[0] + dy * t[1], -dx * t[1] + dy * t[0]
    return np.exp(-0.5 * ((a / s1) ** 2 + (b / s2) ** 2)).astype(np.float32)


def _vung_ma(o, h, w, fw, kieu):
    m = np.zeros((h, w), np.float32)
    for ma, tai, mui, mat in ((50, 234, 129, 33), (280, 454, 358, 263)):
        c = o[ma]
        if kieu == 1:                                           # nâng chéo: từ gò má kéo về phía trên tai
            truc = o[tai] - o[mui] + (o[mat] - o[ma]) * 0.6
            m = np.maximum(m, _elip(h, w, c + (o[tai] - c) * 0.22, truc, 0.16 * fw, 0.075 * fw))
        elif kieu == 2:                                         # ngang dưới mắt (kiểu Hàn), sát mũi hơn
            m = np.maximum(m, _elip(h, w, c * 0.75 + o[mat] * 0.25 + (o[mui] - c) * 0.15, o[tai] - o[mui], 0.13 * fw, 0.065 * fw))
        else:                                                   # tròn trên táo má
            m = np.maximum(m, _elip(h, w, c + (o[tai] - c) * 0.06, o[tai] - o[mui], 0.10 * fw, 0.09 * fw))
    return m


def _vung_mat_phan(o, h, w, fw):
    m = np.zeros((h, w), np.float32)
    bo = np.zeros((h, w), np.float32)
    for mi, may, mat in ((MAT_TREN_T, MAY_DUOI_T, MAT_T), (MAT_TREN_P, MAY_DUOI_P, MAT_P)):
        mi_p = o[mi]
        may_p = o[may]
        # nội suy mép dưới mày ra 9 điểm tương ứng mí
        tt = np.linspace(0, 1, len(may_p))
        tm = np.linspace(0, 1, len(mi_p))
        may9 = np.c_[np.interp(tm, tt, may_p[:, 0]), np.interp(tm, tt, may_p[:, 1])]
        tren = mi_p + (may9 - mi_p) * np.linspace(0.62, 0.42, len(mi_p))[:, None]   # đuôi mắt tán cao hơn
        duoi = mi_p[0] + (mi_p[0] - mi_p[-1]) * 0.18 + (may9[0] - mi_p[0]) * 0.15   # đuôi kéo ra ngoài
        _poly(m, np.vstack([[duoi], mi_p, tren[::-1]]))
        _poly(bo, o[mat])
    k = max(3, int(fw * 0.012)) | 1
    m = np.clip(m - cv2.dilate(bo, np.ones((k, k), np.uint8)), 0, 1)
    m = cv2.GaussianBlur(m, (0, 0), max(1.0, fw * 0.022))
    return m * (1 - cv2.GaussianBlur(cv2.dilate(bo, np.ones((k, k), np.uint8)), (0, 0), max(0.6, fw * 0.004)))


def _theo_vung(m, f, vung, x0, y0, x1, y1, loai, nong):
    """Cắt mặt nạ điểm mốc theo phân vùng khuôn mặt chi tiết (nếu có): giữ phần thật sự là mày / môi, trong vùng
    điểm mốc nới rộng 'nong' px. Không có phân vùng / kết quả rỗng -> trả nguyên mặt nạ cũ."""
    if vung is None:
        return m
    v = vung(f, x0, y0, x1, y1, loai)
    if v is None:
        return m
    gan = cv2.dilate((m > 0.05).astype(np.uint8), np.ones((nong, nong), np.uint8)).astype(np.float32)
    moi = v * gan
    return moi if (moi > 0.5).sum() > 8 else m


def ap(out, mats, p, tham_so_mat, da_mat, vung=None):
    """out BGR uint8. da_mat(W, H): mặt nạ da mặt (đã trừ mắt, mày, môi) – dùng cho má hồng.
    vung(f, X0, Y0, X1, Y1, lớp): mặt nạ phân vùng khuôn mặt chi tiết (khi bật 'Mặt nạ chi tiết'), hoặc None."""
    qs = [tham_so_mat(p, f) for f in mats]
    viec = [(f, q) for f, q in zip(mats, qs) if f.get("lm") is not None and can_chinh(q)]
    if not viec:
        return out
    H, W = out.shape[:2]
    mk_da = None
    kq = out.copy()
    for f, q in viec:
        lm = np.asarray(f["lm"], np.float32)
        fw = float(np.linalg.norm(lm[454] - lm[234])) + 1e-6
        x0, y0 = lm[:468].min(0) - 0.1 * fw
        x1, y1 = lm[:468].max(0) + 0.1 * fw
        x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1 + 1)), int(min(H, y1 + 1))
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        h, w = y1 - y0, x1 - x0
        o = lm - [x0, y0]
        lab = cv2.cvtColor(kq[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        oval = np.zeros((h, w), np.float32)
        _poly(oval, o[_OVAL])
        # ---- má hồng ----
        k = q.get("ma_hong", 0) / 100
        if k:
            if mk_da is None:
                mk_da = np.clip(da_mat(W, H), 0, 1)
            C = mau_lab(q.get("ma_hong_mau"), "ma_hong_mau")
            m = _vung_ma(o, h, w, fw, int(q.get("ma_hong_kieu", 0) or 0)) * mk_da[y0:y1, x0:x1] * oval
            a = (m * 0.55 * k)
            lab[..., 1] += (C[1] - lab[..., 1]) * a * 0.8
            lab[..., 2] += (C[2] - lab[..., 2]) * a * 0.8
            lab[..., 0] += (np.minimum(C[0], lab[..., 0]) - lab[..., 0]) * a * 0.3
        # ---- phấn mắt ----
        k = q.get("mat_phan", 0) / 100
        if k:
            C = mau_lab(q.get("mat_phan_mau"), "mat_phan_mau")
            m = _vung_mat_phan(o, h, w, fw) * oval
            a = m * 0.6 * k
            lab[..., 1] += (C[1] - lab[..., 1]) * a
            lab[..., 2] += (C[2] - lab[..., 2]) * a
            nen = cv2.GaussianBlur(lab[..., 0], (0, 0), max(1.0, fw * 0.02))
            lab[..., 0] += (C[0] - nen) * a * 0.55               # dịch độ sáng trung bình, giữ vân mí
        # ---- kẻ mày ----
        k = q.get("may_dam", 0) / 100
        if k:
            m = np.zeros((h, w), np.float32)
            for ds in (MAY_T, MAY_P):
                _poly(m, o[ds])
            m = _theo_vung(m, f, vung, x0, y0, x1, y1, (2, 3), max(3, int(fw * 0.03)) | 1)
            m = cv2.GaussianBlur(m, (0, 0), max(0.8, fw * 0.008))
            L = lab[..., 0]
            chon = m > 0.3   # [TDM-01] tên riêng: 'vung' là hàm phân vùng, ghi đè -> mặt sau / bước sau văng lỗi
            if chon.any():
                Lm = float(np.percentile(L[chon], 35))           # màu sợi mày
                lab[..., 0] = L - (np.maximum(L - Lm, 0) * 0.6 + 4) * m * k
                lab[..., 1:] *= (1 - 0.15 * m * k)[..., None]
        # ---- son môi ----
        k = q.get("son", 0) / 100
        kb = q.get("son_bong", 0) / 100
        if k or kb:
            moi = np.zeros((h, w), np.float32)
            _poly(moi, o[MOI_NGOAI])
            trong = np.zeros((h, w), np.float32)
            _poly(trong, o[MOI_TRONG])
            mw = float(np.linalg.norm(o[291] - o[61])) + 1e-6
            moi = np.clip(moi - cv2.dilate(trong, np.ones((3, 3), np.uint8)), 0, 1)
            moi = _theo_vung(moi, f, vung, x0, y0, x1, y1, (12, 13), 5)
            moi = cv2.GaussianBlur(moi, (0, 0), max(0.7, mw * 0.025))
            L = lab[..., 0]
            chon = moi > 0.5   # [TDM-01]
            if chon.any():
                if k:
                    C = mau_lab(q.get("son_mau"), "son_mau")
                    a = moi * 0.85 * k
                    Lm = float(np.median(L[chon]))
                    lab[..., 0] = L + (C[0] - Lm) * a * 0.75
                    lab[..., 1] += (C[1] - lab[..., 1]) * a
                    lab[..., 2] += (C[2] - lab[..., 2]) * a
                if kb:                                           # bóng: nổi điểm sáng theo vân môi; âm = lì
                    L = lab[..., 0]
                    ct = L - cv2.GaussianBlur(L, (0, 0), max(1.0, mw * 0.04))
                    p80 = float(np.percentile(L[chon], 80))
                    sang = np.clip((L - p80 + 6) / 12, 0, 1)
                    if kb > 0:
                        lab[..., 0] = L + moi * kb * (10 * sang + 0.6 * ct)
                    else:
                        lab[..., 0] = L + moi * kb * (6 * sang + 0.4 * np.maximum(ct, 0))
        lab[..., 0] = np.clip(lab[..., 0], 0, 100)
        kq[y0:y1, x0:x1] = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
    return kq
