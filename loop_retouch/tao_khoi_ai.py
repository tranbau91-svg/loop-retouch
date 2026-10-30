#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tao_khoi_ai.py – TẠO KHỐI KHUÔN MẶT 3D (kiểu Evoto: Sculpt / Even dodge & burn + Highlight / Contour có kiểu).

Cách làm (không cần mô hình mới, chạy trên máy):
  1. Lưới mặt 3D: mô hình mặt CHUẨN của MediaPipe (468 đỉnh có chiều sâu + 898 tam giác, đọc thẳng từ
     face_landmarker.task) được khớp vào 468 điểm mặt đã nhận trong ảnh (phép chiếu trực giao có tỉ lệ, tách xoay
     bằng SVD) -> mỗi đỉnh có vị trí 3D theo đúng tư thế mặt (nghiêng, quay) và PHÁP TUYẾN bề mặt.
  2. Đo ánh sáng thật trên mặt: độ sáng da (đã làm mờ) tại các đỉnh ≈ a + b·n  ->  hướng sáng l = b/|b| và độ "khối"
     sẵn có |b|. Phần còn lại (L − a − b·n) là các mảng loang sáng / tối không theo khối mặt.
  3. Sculpt (khối 3D): cộng thêm k·(n·l − trung vị) -> mặt có chiều sâu theo ĐÚNG hướng đèn của ảnh (âm = làm phẳng,
     dịu bóng). Mặt đã có khối mạnh thì tự giảm.
     Even (làm đều): trừ phần loang không theo khối mặt (dodge & burn làm đều) – giữ nguyên khối.
     Highlight / Contour: vùng trang điểm định nghĩa trên MẶT CHUẨN 3D (sống mũi, gò má, hõm má, viền hàm, thái
     dương…) nên luôn nằm đúng giải phẫu dù mặt quay; tắt dần ở mép mặt quay ra xa máy. 6 kiểu như Evoto.
  4. Giá trị ở đỉnh -> ảnh bằng "rải điểm + làm mờ chuẩn hoá" (trường mềm, không vệt), chỉ trên da mặt, chỉ kênh
     độ sáng tần số thấp -> giữ nguyên vân da, lỗ chân lông.
"""
import os
import struct
import zipfile

import cv2
import numpy as np

THANH = [("khoi_kieu", 0), ("khoi_ai", 0), ("khoi_deu", 0), ("khoi_sang_ai", 0), ("khoi_toi_ai", 0), ("khoi_huong", 0)]
KHONG_NHAN = {"khoi_kieu", "khoi_huong"}
KIEU = ["Tự nhiên", "Gò má cao", "V-line", "Sống mũi cao", "Mềm mại", "Nam tính"]

# vùng trên mặt chuẩn (cm; x phải ảnh, y lên): (tâm x, tâm y, bán kính) – tâm z lấy theo bề mặt mặt chuẩn
VUNG_SANG = {
    "tran": [(0, 6.2, 1.7), (0, 4.4, 1.0)],
    "song_mui": [(0, 2.6, 0.45), (0, 1.6, 0.45), (0, 0.6, 0.45), (0, -0.3, 0.5)],
    "go_ma": [(-4.3, 0.9, 1.0), (4.3, 0.9, 1.0), (-3.4, 1.3, 0.8), (3.4, 1.3, 0.8)],
    "duoi_mat": [(-2.7, 1.0, 0.75), (2.7, 1.0, 0.75)],
    "cam": [(0, -7.9, 1.0)],
    "moi_tren": [(0, -3.1, 0.45)],
}
VUNG_TOI = {
    "ho_ma": [(-5.0, -2.1, 1.1), (5.0, -2.1, 1.1), (-4.4, -3.2, 0.9), (4.4, -3.2, 0.9)],
    "ham": [],                                   # theo viền mặt chuẩn (dưới gò má), điền khi nạp lưới
    "thai_duong": [(-6.4, 3.6, 1.2), (6.4, 3.6, 1.2)],
    "canh_mui": [(-1.25, 1.2, 0.5), (1.25, 1.2, 0.5), (-1.1, 0.0, 0.45), (1.1, 0.0, 0.45)],
    "chan_toc": [(-4.6, 7.0, 1.3), (4.6, 7.0, 1.3)],
}
# kiểu -> hệ số từng vùng
HE_KIEU = [
    {"tran": 1, "song_mui": 1, "go_ma": 1, "duoi_mat": .6, "cam": .8, "moi_tren": .5,
     "ho_ma": 1, "ham": 1, "thai_duong": .7, "canh_mui": .7, "chan_toc": .4},
    {"tran": .8, "song_mui": .8, "go_ma": 1.6, "duoi_mat": .5, "cam": .6, "moi_tren": .4,
     "ho_ma": 1.7, "ham": .8, "thai_duong": .9, "canh_mui": .6, "chan_toc": .4},
    {"tran": .8, "song_mui": .9, "go_ma": 1, "duoi_mat": .5, "cam": 1.4, "moi_tren": .4,
     "ho_ma": 1.2, "ham": 1.9, "thai_duong": .6, "canh_mui": .6, "chan_toc": .3},
    {"tran": .8, "song_mui": 1.9, "go_ma": .8, "duoi_mat": .5, "cam": .6, "moi_tren": .6,
     "ho_ma": .7, "ham": .7, "thai_duong": .5, "canh_mui": 1.9, "chan_toc": .3},
    {"tran": 1.2, "song_mui": 1, "go_ma": 1.3, "duoi_mat": 1.1, "cam": 1, "moi_tren": .8,
     "ho_ma": .5, "ham": .6, "thai_duong": .4, "canh_mui": .5, "chan_toc": .3},
    {"tran": .6, "song_mui": .9, "go_ma": .6, "duoi_mat": .2, "cam": .5, "moi_tren": .2,
     "ho_ma": 1.4, "ham": 1.6, "thai_duong": 1.2, "canh_mui": .8, "chan_toc": .5},
]
_LUOI = {}


def _varint(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 0x7f) << s
        s += 7
        if c < 0x80:
            return r, i


def _truong(b):
    """Đọc thô một thông điệp protobuf: (số trường, giá trị)."""
    i = 0
    while i < len(b):
        k, i = _varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = _varint(b, i)
            yield f, v
        elif w == 5:
            yield f, struct.unpack("<f", b[i:i + 4])[0]
            i += 4
        elif w == 1:
            i += 8
        elif w == 2:
            n, i = _varint(b, i)
            yield f, b[i:i + n]
            i += n
        else:
            raise ValueError("protobuf không hợp lệ")


def luoi_mat(thu_muc):
    """(V 468×3 mặt chuẩn, T 898×3 tam giác, các vùng sáng / tối theo đỉnh) – từ face_landmarker.task, nạp 1 lần."""
    if "V" in _LUOI:
        return _LUOI["V"], _LUOI["T"], _LUOI["Z"]
    with zipfile.ZipFile(os.path.join(thu_muc, "face_landmarker.task")) as z:
        b = z.read("geometry_pipeline_metadata_landmarks.binarypb")
    mesh = next(v for f, v in _truong(b) if f == 1)            # canonical_mesh (Mesh3d)
    vb = [v for f, v in _truong(mesh) if f == 3]                 # x y z u v
    ib = [v for f, v in _truong(mesh) if f == 4]
    V = np.array(vb, np.float32).reshape(-1, 5)[:, :3]
    T = np.array(ib, np.int32).reshape(-1, 3)
    if V.shape[0] != 468 or T.max() >= 468:
        raise ValueError("lưới mặt chuẩn không đúng")
    # viền hàm: đỉnh viền mặt phía dưới gò má, lùi vào trong 8 %
    oval = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
            148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
    VUNG_TOI["ham"] = [(float(V[i, 0]) * 0.9, float(V[i, 1]) * 0.96 + 0.3, 0.85) for i in oval if V[i, 1] < -2.0]

    def trong_so(vung):
        out = {}
        for ten, ds in vung.items():
            w = np.zeros(468, np.float32)
            for cx, cy, r in ds:
                c = V[np.argmin((V[:, 0] - cx) ** 2 + (V[:, 1] - cy) ** 2)]          # tâm nằm trên bề mặt
                w = np.maximum(w, np.exp(-np.sum((V - c) ** 2, 1) / (2 * r * r)))
            out[ten] = w
        return out
    _LUOI.update(V=V, T=T, Z=(trong_so(VUNG_SANG), trong_so(VUNG_TOI)))
    return _LUOI["V"], _LUOI["T"], _LUOI["Z"]


def dung_3d(lm, V, T):
    """Khớp mặt chuẩn vào 468 điểm ảnh -> (toạ độ 3D đỉnh (x, y lên, z về máy) theo px, pháp tuyến đỉnh)."""
    P = np.asarray(lm[:468], np.float64)
    Q = np.c_[P[:, 0], -P[:, 1]]
    Vc = V.astype(np.float64) - V.mean(0)
    Qc = Q - Q.mean(0)
    M = np.linalg.lstsq(Vc, Qc, rcond=None)[0].T                 # 2×3: phép chiếu affine
    U, S, Wt = np.linalg.svd(M, full_matrices=False)
    R2 = U @ Wt                                                   # 2 hàng trực chuẩn của phép xoay
    r3 = np.cross(R2[0], R2[1])
    z = float(S.mean()) * (Vc @ r3)
    if np.corrcoef(z, Vc[:, 2])[0, 1] < 0:                        # phép khớp bị lật gương
        z = -z
    X = np.c_[Qc, z]
    a, b, c = X[T[:, 0]], X[T[:, 1]], X[T[:, 2]]
    fn = np.cross(b - a, c - a)
    n = np.zeros_like(X)
    for k in range(3):
        np.add.at(n, T[:, k], fn)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    if n[:, 2].mean() < 0:
        n = -n
    return X, n


def _rai(h, w, pts, vals, sig):
    """Giá trị ở các đỉnh -> trường mềm trên ảnh (rải điểm + làm mờ chuẩn hoá) và độ phủ 0..1."""
    xi = np.clip(np.round(pts[:, 0]).astype(int), 0, w - 1)
    yi = np.clip(np.round(pts[:, 1]).astype(int), 0, h - 1)
    acc = np.zeros((h, w), np.float32)
    dem = np.zeros((h, w), np.float32)
    np.add.at(acc, (yi, xi), vals.astype(np.float32))
    np.add.at(dem, (yi, xi), 1.0)
    acc, dem = cv2.GaussianBlur(acc, (0, 0), sig), cv2.GaussianBlur(dem, (0, 0), sig)
    phu = np.clip(dem / max(float(np.percentile(dem[dem > 0], 60)) if (dem > 0).any() else 1, 1e-6), 0, 1)
    return acc / np.maximum(dem, 1e-6), phu


def can_chinh(q):
    return any(q.get(k, 0) for k in ("khoi_ai", "khoi_deu", "khoi_sang_ai", "khoi_toi_ai"))


def ap(out, mats, p, tham_so_nguoi, da_mat, thu_muc):
    """out BGR uint8. da_mat(W, H) -> mặt nạ da mặt (0..1, đã trừ mắt, mày, môi) của mọi người."""
    qs = [tham_so_nguoi(p, f) for f in mats]
    viec = [(f, q) for f, q in zip(mats, qs) if f.get("lm") is not None and len(f["lm"]) >= 468 and can_chinh(q)]
    if not viec:
        return out
    V, T, (ZS, ZT) = luoi_mat(thu_muc)
    H, W = out.shape[:2]
    mk_tat_ca = np.clip(da_mat(W, H), 0, 1).astype(np.float32)
    kq = out.copy()
    for f, q in viec:
        lm = np.asarray(f["lm"], np.float32)[:468]
        x0, y0 = lm.min(0)
        x1, y1 = lm.max(0)
        fw = float(max(x1 - x0, 8))
        m = fw * 0.12
        x0, y0 = int(max(0, x0 - m)), int(max(0, y0 - m))
        x1, y1 = int(min(W, x1 + m + 1)), int(min(H, y1 + m + 1))
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        mk = mk_tat_ca[y0:y1, x0:x1]
        if mk.max() <= 0:
            continue
        h, w = mk.shape
        pts = lm - [x0, y0]
        X, n = dung_3d(lm, V, T)
        lab = cv2.cvtColor(kq[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
        L = lab[..., 0]
        Lm = cv2.GaussianBlur(L * mk, (0, 0), fw * 0.035) / np.maximum(cv2.GaussianBlur(mk, (0, 0), fw * 0.035), 1e-3)
        xi = np.clip(pts[:, 0].astype(int), 0, w - 1)
        yi = np.clip(pts[:, 1].astype(int), 0, h - 1)
        e = max(3, int(fw * 0.06)) | 1                            # chỉ đo ở da đã co vào trong: mép da lẫn tóc, bóng
        mk_trong = cv2.erode((mk > 0.5).astype(np.uint8), np.ones((e, e), np.uint8))
        Lv, co = Lm[yi, xi], mk_trong[yi, xi] > 0
        # 2. đo ánh sáng thật: L ≈ a + b·n
        l_doan = np.array([0, 0.35, 0.94])
        a0, manh, du = float(np.median(Lv[co])) if co.any() else 60.0, 0.0, np.zeros(468)
        if co.sum() >= 40:
            A = np.c_[np.ones(co.sum()), n[co]]
            hs = np.linalg.lstsq(A, Lv[co], rcond=None)[0]
            b = hs[1:]
            manh = float(np.linalg.norm(b))
            if manh > 2:
                l_doan = 0.7 * b / manh + 0.3 * l_doan
            du[co] = Lv[co] - A @ hs
        l = l_doan / np.linalg.norm(l_doan)
        goc = float(q.get("khoi_huong", 0)) / 100 * np.radians(60)   # xoay hướng sáng quanh trục dọc
        if goc:
            c, s = np.cos(goc), np.sin(goc)
            l = np.array([c * l[0] + s * l[2], l[1], -s * l[0] + c * l[2]])
        d0, d = np.zeros(468), np.zeros(468)          # d0: chỉ phân bố lại sáng tối (trung bình 0), d: highlight / contour
        huong = np.clip(n[:, 2] * 1.6 - 0.25, 0, 1)               # tắt dần ở mép mặt quay ra xa máy
        # 3. sculpt: theo đúng hướng đèn; mặt đã có khối mạnh thì tự giảm (âm = làm phẳng, dịu bóng)
        k = float(q.get("khoi_ai", 0)) / 100
        if k:
            tu = np.clip(1.25 - manh / 14, 0.35, 1.0) if k > 0 else 1.0
            d0 += k * tu * 16 * (n @ l)
        k = float(q.get("khoi_deu", 0)) / 100
        if k:                                                     # mảng loang ở giữa mặt; mép mặt là khối, giữ
            d0 -= k * 0.85 * np.clip(du, -7, 7) * huong
        he = HE_KIEU[int(np.clip(q.get("khoi_kieu", 0) or 0, 0, len(HE_KIEU) - 1))]
        k = float(q.get("khoi_sang_ai", 0)) / 100
        if k:
            d += k * 9 * huong * np.clip(sum(he[t] * ZS[t] for t in ZS), 0, 1.6)
        k = float(q.get("khoi_toi_ai", 0)) / 100
        if k:
            d -= k * 8 * np.clip(sum(he[t] * ZT[t] for t in ZT), 0, 1.6) * np.clip(huong + 0.35, 0, 1)
        if not (np.abs(d).max() > 0.05 or np.ptp(d0) > 0.05):
            continue
        # 4. trường mềm trên ảnh, chỉ trên da mặt. Khối 3D + làm đều: trừ trung bình theo DIỆN TÍCH da (đỉnh lưới dày ở
        # mắt, môi nên trung bình theo đỉnh bị lệch) -> mặt không sáng lên / tối đi, chỉ phân bố lại sáng tối
        sig = fw * 0.05
        dL, phu = _rai(h, w, pts, d, sig)
        w_da = mk * phu
        if np.ptp(d0) > 0.05:
            f0, _ = _rai(h, w, pts, d0, sig)
            dL += f0 - float((f0 * w_da).sum() / max(w_da.sum(), 1e-6))
        dL *= w_da
        lab[..., 0] = np.clip(L + dL, 0, 100)
        cr = np.clip(1 + 0.25 * dL / np.maximum(L, 20), 0.8, 1.15)  # tối đi thì bớt đậm màu như bóng thật
        lab[..., 1] *= cr
        lab[..., 2] *= cr
        kq[y0:y1, x0:x1] = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
    return kq
