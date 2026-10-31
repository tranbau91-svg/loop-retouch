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


# ===================== GỢI Ý TỰ ĐỘNG + HÌNH MINH HOẠ =====================
def do_mat(out, f, mk_tat_ca, V, T):
    """Đo một mặt: độ khối sẵn có (manh), độ loang sáng tối (loang, độ lệch chuẩn L*), tỉ lệ rộng / cao mặt,
    hướng sáng. None nếu không đo được."""
    H, W = out.shape[:2]
    lm = np.asarray(f["lm"], np.float32)[:468]
    x0, y0 = lm.min(0)
    x1, y1 = lm.max(0)
    fw = float(max(x1 - x0, 8))
    m = fw * 0.12
    x0, y0 = int(max(0, x0 - m)), int(max(0, y0 - m))
    x1, y1 = int(min(W, x1 + m + 1)), int(min(H, y1 + m + 1))
    if x1 - x0 < 16 or y1 - y0 < 16:
        return None
    mk = mk_tat_ca[y0:y1, x0:x1]
    h, w = mk.shape
    pts = lm - [x0, y0]
    X, n = dung_3d(lm, V, T)
    L = cv2.cvtColor(out[y0:y1, x0:x1].astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
    Lm = cv2.GaussianBlur(L * mk, (0, 0), fw * 0.035) / np.maximum(cv2.GaussianBlur(mk, (0, 0), fw * 0.035), 1e-3)
    xi, yi = np.clip(pts[:, 0].astype(int), 0, w - 1), np.clip(pts[:, 1].astype(int), 0, h - 1)
    e = max(3, int(fw * 0.06)) | 1
    co = cv2.erode((mk > 0.5).astype(np.uint8), np.ones((e, e), np.uint8))[yi, xi] > 0
    if co.sum() < 40:
        return None
    A = np.c_[np.ones(co.sum()), n[co]]
    hs = np.linalg.lstsq(A, Lm[yi, xi][co], rcond=None)[0]
    du = Lm[yi, xi][co] - A @ hs
    rong = float(np.linalg.norm(lm[454] - lm[234]))
    cao = float(np.linalg.norm(lm[152] - lm[10]))
    return {"manh": float(np.linalg.norm(hs[1:])), "loang": float(np.std(du)), "ty": rong / max(cao, 1.0),
            "huong": (hs[1:] / max(np.linalg.norm(hs[1:]), 1e-6)).tolist(), "L": float(hs[0])}


_NU = {"co_dau", "nu", "nu_lon", "cap_doi"}
_NAM = {"chu_re", "nam", "nam_lon"}
_LON = {"nu_lon", "nam_lon", "bo_me", "bo_me_co_dau", "bo_me_chu_re"}


def goi_y_mot(d, loai):
    """Thông số tạo khối gợi ý cho một mặt đã đo (d) theo vai, kèm lý do."""
    ly = []
    nu, nam, lon, tre = loai in _NU, loai in _NAM, loai in _LON, loai == "tre_em"
    if d["ty"] >= 0.86:
        kieu, ly = (2 if not nam else 5), ["mặt tròn / rộng → gọt viền hàm (V-line)" if not nam else "mặt rộng → khối nam tính"]
    elif d["ty"] <= 0.74:
        kieu, ly = (1 if not nam else 0), ["mặt dài → nhấn gò má, bớt sáng trán & cằm"]
    else:
        kieu = 5 if nam else 4 if nu else 0
        ly = ["mặt cân đối → " + KIEU[kieu].lower()]
    ai = float(np.clip(52 - 3.5 * d["manh"], 5, 50))
    ly.append("ánh sáng phẳng, mặt thiếu khối" if d["manh"] < 5 else "mặt đã có khối mạnh – chỉ thêm nhẹ" if d["manh"] > 10
              else "ánh sáng có khối vừa")
    deu = float(np.clip(d["loang"] * 12, 10, 55))
    if d["loang"] > 3:
        ly.append("da loang sáng tối → làm đều nhiều hơn")
    sang = 18 if nam else 38
    toi = (42 if d["ty"] >= 0.86 else 22) + (10 if nam else 0)
    if d["manh"] < 5:
        sang += 8
    if lon:
        ai, toi, sang, deu = min(ai, 15), min(toi, 8), min(sang, 15), max(deu, 35)
        ly.append("người lớn tuổi: chủ yếu làm đều, không đắp contour")
    if tre:
        ai, toi, sang, deu = 0, 0, 0, min(deu, 15)
        ly = ["trẻ em: chỉ làm đều rất nhẹ"]
    return {"khoi_kieu": kieu, "khoi_ai": round(ai), "khoi_deu": round(deu), "khoi_sang_ai": round(sang),
            "khoi_toi_ai": round(toi), "khoi_huong": 0}, ly


def goi_y(out, mats, da_mat, thu_muc, nhom_cua):
    """Gợi ý theo NHÓM người: {nhóm: {"ts": thông số, "ly": [lý do], "so": số mặt}}. nhom_cua(f) -> khoá nhóm."""
    V, T, _ = luoi_mat(thu_muc)
    H, W = out.shape[:2]
    mk = np.clip(da_mat(W, H), 0, 1).astype(np.float32)
    theo = {}
    for f in mats:
        if f.get("lm") is None or len(f["lm"]) < 468:
            continue
        d = do_mat(out, f, mk, V, T)
        if d is None:
            continue
        theo.setdefault(nhom_cua(f) or "tat_ca", []).append((d, f.get("vai") or f.get("nhom") or ""))
    kq = {}
    for g, ds in theo.items():
        loai = max(set(v for _, v in ds), key=[v for _, v in ds].count)
        tb = {k: float(np.median([d[k] for d, _ in ds])) for k in ("manh", "loang", "ty")}
        ts, ly = goi_y_mot(tb, loai if loai else g)
        kq[g] = {"ts": ts, "ly": ly, "so": len(ds), "do": {k: round(v, 2) for k, v in tb.items()}}
    return kq


def _trong_so_kieu(q, ZS, ZT):
    he = HE_KIEU[int(np.clip(q.get("khoi_kieu", 0) or 0, 0, len(HE_KIEU) - 1))]
    s = np.clip(sum(he[t] * ZS[t] for t in ZS), 0, 1.6) * float(q.get("khoi_sang_ai", 0)) / 100
    t = np.clip(sum(he[t] * ZT[t] for t in ZT), 0, 1.6) * float(q.get("khoi_toi_ai", 0)) / 100
    return s, t


def _hien_vung(q, k):
    """Độ đậm hiển thị của vùng (0..1): luôn thấy vị trí vùng, đậm dần theo mức đang kéo."""
    return 0.35 + 0.55 * min(1.0, float(q.get(k, 0)) / 60)


def _phu_mau(img, pts, sv, tv, q, sig, mk=None):
    """Tô vùng Highlight (vàng nhạt) / Contour (nâu) mềm lên ảnh tại các điểm 'pts' (trọng số đỉnh sv, tv)."""
    h, w = img.shape[:2]
    fs, phu = _rai(h, w, pts, sv, sig)
    ft, _ = _rai(h, w, pts, tv, sig)
    fs, ft = fs * phu, ft * phu
    chuan = lambda a: max(float(np.percentile(a[a > 0.02], 92)) if (a > 0.02).any() else 1.0, 1e-6)
    fs = fs / chuan(fs) * _hien_vung(q, "khoi_sang_ai")
    ft = ft / chuan(ft) * _hien_vung(q, "khoi_toi_ai")
    if mk is not None:
        fs, ft = fs * mk, ft * mk
    fs, ft = np.clip(fs, 0, 1)[..., None], np.clip(ft, 0, 1)[..., None]
    out = img.astype(np.float32)
    out = out * (1 - 0.75 * ft) + np.array([45, 85, 150], np.float32) * 0.75 * ft
    out = out * (1 - 0.8 * fs) + np.array([150, 245, 255], np.float32) * 0.8 * fs
    return np.clip(out, 0, 255).astype(np.uint8)


def minh_hoa(q, thu_muc, co=360, goc_quay=25):
    """Ảnh BGR minh hoạ 3D trên mặt chuẩn: khối sáng tối theo hướng sáng (Sculpt), vùng Highlight (vàng nhạt) và
    Contour (nâu) theo kiểu đang chọn (luôn thấy vị trí, đậm theo mức), mặt quay nghiêng 'goc_quay' độ."""
    V, T, (ZS, ZT) = luoi_mat(thu_muc)
    a = np.radians(goc_quay)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    P = (V - V.mean(0)) @ R.T
    tri = P[T]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
    fn *= np.sign(fn[:, 2:3] + 1e-9)
    l = np.array([0, 0.35, 0.94])
    g = float(q.get("khoi_huong", 0)) / 100 * np.radians(60)
    l = np.array([np.cos(g) * l[0] + np.sin(g) * l[2], l[1], -np.sin(g) * l[0] + np.cos(g) * l[2]])
    k_ai = float(q.get("khoi_ai", 0)) / 100
    lam = np.clip(fn @ l, 0, 1)
    nen = np.array([150, 178, 222], np.float32)                       # màu da (BGR)
    c = nen[None] * (0.55 + 0.45 * lam[:, None] * (1 + 0.6 * k_ai) - 0.25 * k_ai * (1 - lam[:, None]))
    s = co * 0.8 / float(np.ptp(P[:, :2], 0).max())
    xy = np.c_[P[:, 0] * s + co / 2, -P[:, 1] * s + co * 0.52]
    img = np.full((co, co, 3), 246, np.uint8)
    mk = np.zeros((co, co), np.uint8)
    for i in np.argsort(tri[:, :, 2].mean(1)):                       # vẽ từ xa đến gần
        p4 = np.round(xy[T[i]] * 4).astype(np.int32)
        cv2.fillConvexPoly(img, p4, tuple(int(v) for v in np.clip(c[i], 0, 255)), cv2.LINE_AA, shift=2)
        cv2.fillConvexPoly(mk, p4, 1, cv2.LINE_8, shift=2)
    img = cv2.GaussianBlur(img, (0, 0), 0.8)
    # vùng trang điểm: chỉ các đỉnh quay về phía máy (không lộ vùng ở má khuất)
    nv = np.zeros_like(P)
    for j in range(3):
        np.add.at(nv, T[:, j], fn)
    thay = (nv[:, 2] / np.maximum(np.linalg.norm(nv, axis=1), 1e-9)) > 0.15
    sv, tv = _trong_so_kieu(dict(q, khoi_sang_ai=100, khoi_toi_ai=100), ZS, ZT)
    img = _phu_mau(img, xy[thay], sv[thay], tv[thay], q, co * 0.025, cv2.erode(mk, np.ones((3, 3), np.uint8)).astype(np.float32))
    # mũi tên hướng sáng
    o = np.array([co * 0.86, co * 0.12])
    d = np.array([l[0], -l[1]]) * co * 0.09
    cv2.circle(img, tuple(int(v) for v in o - d * 1.4), int(co * 0.025), (40, 200, 255), -1, cv2.LINE_AA)
    cv2.arrowedLine(img, tuple(int(v) for v in o - d), tuple(int(v) for v in o + d * 0.6), (40, 140, 220), 2,
                    cv2.LINE_AA, tipLength=0.35)
    return img


def minh_hoa_anh(out, f, q, thu_muc, co=360):
    """Vùng Highlight / Contour của kiểu đang chọn vẽ lên KHUÔN MẶT THẬT (đúng tư thế người đó)."""
    V, T, (ZS, ZT) = luoi_mat(thu_muc)
    H, W = out.shape[:2]
    lm = np.asarray(f["lm"], np.float32)[:468]
    x0, y0 = lm.min(0)
    x1, y1 = lm.max(0)
    fw = float(max(x1 - x0, 8))
    m = fw * 0.25
    x0, y0 = int(max(0, x0 - m)), int(max(0, y0 - m))
    x1, y1 = int(min(W, x1 + m + 1)), int(min(H, y1 + m + 1))
    X, n = dung_3d(lm, V, T)
    huong = np.clip(n[:, 2] * 1.6 - 0.25, 0, 1)
    sv, tv = _trong_so_kieu(dict(q, khoi_sang_ai=100, khoi_toi_ai=100), ZS, ZT)
    roi = _phu_mau(out[y0:y1, x0:x1], lm - [x0, y0], sv * huong, tv * np.clip(huong + 0.35, 0, 1), q, fw * 0.05)
    h, w = roi.shape[:2]
    s = co / max(h, w)
    return cv2.resize(roi, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
