#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
da_ai.py – ĐIỀU CHỈNH DA kiểu Evoto cho Loop Retouch: kết cấu da + màu da + đồng bộ màu da nhiều người.

Vùng da: lớp "da mặt" / "da thân" của mô hình phân vùng selfie (lõi), cắt theo viền người của Apple Vision; mỗi điểm
ảnh biết thuộc người nào (mat_na_ai) nên đo được màu da TRUNG BÌNH của từng người (Lab) và chỉnh riêng từng người:
  - AI đồng bộ màu da nhiều người: kéo màu da từng người về màu da chung của cả nhóm (đứng chung không người đỏ người vàng);
  - chọn tông màu da (bảng màu / ống hút) + mức độ thay đổi; độ ấm, tông (xanh lá ↔ hồng);
  - AI đồng nhất màu da mặt / đều màu da thân: làm đều các mảng ửng đỏ, sạm trong vùng da (giữ nguyên vân da);
  - màu da thân theo màu da mặt; xoá vết rám nắng (đốm sậm hơn xung quanh);
  - kết cấu: độ bóng (+ bóng / − lì), kết cấu vân, độ nét, mềm mượt (toả sáng nhẹ); kiểu Matte / Satin / Mềm mượt.
Chỉ dịch chuyển màu trung bình + làm đều sắc độ; độ sáng chi tiết (lỗ chân lông, vân da) giữ nguyên.
Mỗi người dùng thông số theo NHÓM của mình (Cô dâu, Chú rể… – hệ nhóm của lõi).
"""
import cv2
import numpy as np

THANH = [
    ("da_kieu", 0), ("do_bong", 0), ("ket_cau_van", 0), ("do_net_da", 0), ("da_mem", 0),
    ("dong_bo_nhieu", 0), ("deu_mat", 0), ("da_than_theo_mat", 0), ("deu_than", 0),
    ("da_tong", 0), ("da_tong_L", 0), ("da_tong_a", 0), ("da_tong_b", 0), ("da_am", 0), ("da_tint", 0), ("ram_nang", 0),
    ("da_sang_nen", 0), ("ha_nen", 0), ("da_hoc", 0), ("da_hoc_L", 0), ("da_hoc_a", 0), ("da_hoc_b", 0),
    ("da_hoc_khop", 0), ("da_keo_L", 0), ("da_keo_a", 0), ("da_keo_b", 0), ("da_cong_L", 0), ("da_cong_a", 0), ("da_cong_b", 0)]
# Độ sáng da mặt (L*) đẹp theo đối tượng – cô dâu trang điểm sáng nhất, nam / người lớn tuổi trầm hơn, giữ khối
L_DEP = {"co_dau": 76, "cap_doi": 74, "nu": 71, "tre_em": 72, "nu_lon": 68, "chu_re": 67, "bo_me": 66, "nam": 65,
         "nam_lon": 63}
KHOA = [k for k, _ in THANH]
_HOC = ("da_hoc_L", "da_hoc_a", "da_hoc_b", "da_hoc_khop", "da_keo_L", "da_keo_a", "da_keo_b",
        "da_cong_L", "da_cong_a", "da_cong_b")       # đích + mức kéo học từ cặp ảnh (đi kèm "da_hoc")
KHONG_NHAN = {"da_kieu", "da_tong_L", "da_tong_a", "da_tong_b", "ram_nang", "ha_nen", *_HOC}   # lựa chọn / màu đích: không nhân "trượt tổng"
DICH = ("da_tong", "da_tong_L", "da_tong_a", "da_tong_b", "ha_nen", *_HOC)  # tự nó không chỉnh gì
# bảng tông màu da (L*, a*, b*) – màu da trung bình sau chỉnh
# (tên, L*, a*, b* đích, màu ô hiển thị – giống bảng của Evoto)
TONG_DA = [("Trắng sứ", 80, 6, 9, "#ffffff"), ("Hồng phấn", 76, 12, 10, "#ebd3d7"), ("Trắng lạnh", 78, 5, 6, "#e7f2fb"),
           ("Kem ngà", 76, 7, 17, "#f2e3cc"), ("Nâu hồng", 60, 16, 14, "#ad8075"), ("Bánh mật", 60, 14, 22, "#b5856a"),
           ("Nâu trầm", 44, 10, 12, "#6f554f"), ("Nâu sô-cô-la", 40, 14, 20, "#6b4637")]
# kiểu kết cấu da -> (độ bóng, kết cấu vân, mềm mượt)
KIEU = {1: ("Matte", -60, -5, 0), 2: ("Satin", 25, -5, 10), 3: ("Mềm mượt", 35, -30, 45)}


def can_chinh(q):
    if q.get("da_tong", 0) and q.get("da_tong_L", 0) > 0:
        return True
    return any(q.get(k, 0) for k in KHOA if k not in DICH)


def L_dep(loai):
    return L_DEP.get(loai, L_DEP.get({"bo_me_co_dau": "bo_me", "bo_me_chu_re": "bo_me"}.get(loai, ""), 69))


def lech_vai(loai):
    """Da theo mẫu đã học: vai sáng / trầm hơn mức chung bao nhiêu (nhẹ hơn L_DEP – Evoto giữ các mặt khá đều)."""
    return 0.6 * (L_dep(loai) - 69)


def do_ma(lab, f):
    """(L*, a*, b*) trung vị ở 2 má (tránh mắt, mày, miệng, tóc) – cùng một cách đo lúc học và lúc áp."""
    H, W = lab.shape[:2]
    x, y, w, h = [int(v) for v in f["box"]]
    v = []
    for x0, x1 in ((0.12, 0.35), (0.65, 0.88)):
        o = lab[max(0, y + int(.5 * h)):min(H, y + int(.68 * h)), max(0, x + int(x0 * w)):min(W, x + int(x1 * w))]
        if o.size:
            v.append(o.reshape(-1, 3))
    if not v or sum(len(a) for a in v) < 12:
        return None
    return np.median(np.concatenate(v), axis=0)


def _mo_chuan(x, m, s):
    """Làm mờ x CHỈ trong vùng m (không lem màu nền / áo vào da). Bán kính lớn (mặt cận 1700 px: σ ~170 px) tính trên
    ảnh thu nhỏ rồi phóng lại – kết quả mượt như nhau, nhanh hơn hàng chục lần (trước: 6,6 giây / ảnh cận mặt)."""
    q = int(min(8, max(1, s // 6)))
    if q > 1 and min(x.shape[:2]) >= 32 * q:
        H, W = x.shape[:2]
        nho = lambda z: cv2.resize(z, (W // q, H // q), interpolation=cv2.INTER_AREA)
        xm, mm = nho(x * m), nho(m)
        r = cv2.GaussianBlur(xm, (0, 0), s / q) / np.maximum(cv2.GaussianBlur(mm, (0, 0), s / q), 1e-3)
        return cv2.resize(r, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(x * m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3)


def _nhan_gan_nhat(mats, W, H):
    """Không có nhãn từng người (máy không có Vision): gán mỗi điểm cho khuôn mặt gần nhất theo chiều ngang."""
    cx = np.array([f["box"][0] + f["box"][2] / 2 for f in mats], np.float32)
    nhan_cot = np.argmin(np.abs(np.arange(W, dtype=np.float32)[:, None] - cx[None, :]), axis=1).astype(np.int32)
    return np.repeat(nhan_cot[None, :], H, 0)


def ap_da(out, mats, p, tham_so_nguoi, mat_na_nguoi, nhan_nguoi):
    """mat_na_nguoi(loai, W, H) -> mặt nạ lớp da (0..1) của mọi người; nhan_nguoi(W, H) -> nhãn từng người hoặc None."""
    if not mats:
        return out
    qs = [tham_so_nguoi(p, f) for f in mats]
    if not any(can_chinh(q) for q in qs):
        return out
    H, W = out.shape[:2]
    n = len(mats)
    mf = np.clip(mat_na_nguoi((3,), W, H), 0, 1).astype(np.float32)          # da mặt
    mb = np.clip(mat_na_nguoi((2,), W, H), 0, 1).astype(np.float32)          # da cổ, vai, tay, chân
    if mf.max() <= 0 and mb.max() <= 0:
        return out
    nhan = nhan_nguoi(W, H)
    if nhan is None:
        nhan = _nhan_gan_nhat(mats, W, H)
    idx = np.where(nhan >= 0, nhan, n).astype(np.int32)                       # n = nền
    for i, f in enumerate(mats):            # vùng quanh khuôn mặt luôn thuộc người đó (tách người đôi khi sót mặt)
        x, y, w, h = [int(round(v)) for v in f["box"]]
        x0, y0, x1, y1 = max(0, x - w // 4), max(0, y - h // 4), min(W, x + w + w // 4), min(H, y + h + h // 3)
        o = idx[y0:y1, x0:x1]
        o[o == n] = i
    lab = cv2.cvtColor(out.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)

    def tb(m):
        chon = m > 0.5
        dem = np.bincount(idx[chon], minlength=n + 1)[:n].astype(np.float64)
        s = np.stack([np.bincount(idx[chon], weights=lab[..., c][chon], minlength=n + 1)[:n] for c in range(3)], 1)
        return s / np.maximum(dem, 1)[:, None], dem
    tb_mat, dem_mat = tb(mf)
    tb_than, dem_than = tb(mb)
    co_mat = dem_mat > 15
    tb_mat = np.where(co_mat[:, None], tb_mat, tb_than)                       # mặt quá nhỏ: dùng da thân
    co_mat = co_mat | (dem_than > 15)
    if not co_mat.any():
        return out
    chung = np.median(tb_mat[co_mat], axis=0)
    tb_mat[~co_mat] = chung                                                   # không đo được: coi như màu chung

    SF = np.zeros((n + 1, 3), np.float32)                                    # dịch màu da mặt từng người
    SB = np.zeros((n + 1, 3), np.float32)                                    # dịch màu da thân
    V = {k: np.zeros(n + 1, np.float32) for k in ("deu_mat", "deu_than", "ram_nang", "van", "bong", "mem", "net")}
    w_L = np.array([0.6, 1, 1], np.float32)
    for i, q in enumerate(qs):
        kieu = KIEU.get(int(q.get("da_kieu", 0) or 0))
        bong, van, mem = (kieu[1], kieu[2], kieu[3]) if kieu else (0, 0, 0)
        V["bong"][i] = (q.get("do_bong", 0) + bong) / 100
        V["van"][i] = (q.get("ket_cau_van", 0) + van) / 100
        V["mem"][i] = (q.get("da_mem", 0) + mem) / 100
        V["net"][i] = q.get("do_net_da", 0) / 100
        V["deu_mat"][i] = q.get("deu_mat", 0) / 100
        V["deu_than"][i] = q.get("deu_than", 0) / 100
        V["ram_nang"][i] = 1.0 if q.get("ram_nang", 0) else 0.0
        goc = tb_mat[i].astype(np.float32)
        s = np.zeros(3, np.float32)
        k = q.get("dong_bo_nhieu", 0) / 100
        if k:
            s += (chung - goc) * k * w_L
        k = q.get("da_tong", 0) / 100
        if k and q.get("da_tong_L", 0) > 0:
            dich = np.array([q["da_tong_L"], q["da_tong_a"], q["da_tong_b"]], np.float32)
            s += (dich - (goc + s)) * k * np.array([0.5, 1, 1], np.float32)
        s[2] += q.get("da_am", 0) / 100 * 8
        s[1] += q.get("da_tint", 0) / 100 * 8
        # da theo mẫu đã học: kéo MỘT PHẦN về đích (theo vai), có giới hạn -> mặt tối nâng nhiều, da ngăm không bị tẩy
        k = q.get("da_hoc", 0) / 100
        # mặt KHÔNG có điểm mốc (ảnh cận cắt nửa mặt, mặt nghiêng…): khung mặt chỉ là ước lượng thô -> đo "2 má" theo tỉ
        # lệ khung rơi vào cằm / bóng cổ (đo tối -> kéo sáng tối đa, cổ trắng bệt, mất bóng quai hàm – lỗi P1410172; đo
        # thử: không kéo thì cổ 140,3 – Evoto 140,1). Mặt đó KHÔNG kéo về đích da (màu chung của bảng màu vẫn áp).
        tin = mats[i].get("lm") is not None
        if k and q.get("da_hoc_L", 0) > 0 and tin:
            ma = do_ma(lab, mats[i])
            hien = (ma if ma is not None else goc) + s
            dich = np.array([q["da_hoc_L"] + lech_vai(mats[i].get("vai") or mats[i].get("nhom") or ""),
                             q["da_hoc_a"], q["da_hoc_b"]], np.float32)
            # mức kéo β + lượng cộng chung c học từ chính cặp ảnh (chưa học được: kéo 60/60/50 %)
            if q.get("da_hoc_khop"):
                keo = np.array([q.get("da_keo_" + c, 0) for c in "Lab"], np.float32)
                cong = np.array([q.get("da_cong_" + c, 0) for c in "Lab"], np.float32)
            else:
                keo, cong = np.array([0.6, 0.6, 0.5], np.float32), np.zeros(3, np.float32)
            d = (cong + (dich - hien) * keo) * k
            s += np.clip(d, [-6 * k, -5 * k, -5 * k], [14 * k, 5 * k, 5 * k]).astype(np.float32)
        SF[i] = s
        sb = s.copy()
        k = q.get("da_than_theo_mat", 0) / 100
        if k and dem_than[i] > 15:
            sb += (goc - tb_than[i]) * k * w_L
        SB[i] = sb
    # dịch màu trung bình. Độ sáng nâng / hạ kiểu PHƠI SÁNG quanh điểm đen (L*=12): vùng sáng đổi nhiều, mắt, mi, mày,
    # bóng tối gần như giữ nguyên -> không bị mờ đục như cộng đều một lượng (so với EVOTO trên 14 mặt S52).
    w_mat, w_than = mf, mb * (1 - mf)
    if len(tb_mat) == n:
        L0 = lab[..., 0]
        # 1. mặt tương phản sáng-tối rất mạnh (nắng gắt, nửa mặt trong bóng): độ tối là ÁNH SÁNG chứ không phải màu da
        #    -> kéo sáng ít lại (S52 P1463673: trung vị da 17, vùng sáng 58 – kéo đủ thì vùng sáng lên 93, cháy trắng).
        chon = mf > 0.5
        kc = np.ones(n + 1, np.float32)
        for i in range(n):
            v = L0[chon & (idx == i)]
            if v.size > 200:
                p10, p90 = np.percentile(v, (10, 90))
                kc[i] = float(np.clip(1.7 - (p90 - p10) / 50.0, 0.35, 1.0))
        SF[:, 0] = np.where(SF[:, 0] > 0, SF[:, 0] * kc, SF[:, 0])
        SB[:, 0] = np.where(SB[:, 0] > 0, SB[:, 0] * kc, SB[:, 0])
        # 2. nâng theo đường cong: nhiều ở vùng tối & trung tông, giảm dần về vùng sáng (0 ở L*=97), giữ điểm đen -> không
        #    mờ đục, không cháy. Chuẩn hoá để độ sáng TRUNG BÌNH của da đổi đúng lượng SF (đo trên chính mặt đó).
        bu = (np.clip((L0 - 4.0) / 26.0, 0, 1) * np.clip((97.0 - L0) / 40.0, 0, 1)).astype(np.float32)
        tb_bu = np.ones(n + 1, np.float32)
        for i in range(n):
            v = bu[chon & (idx == i)]
            if v.size > 20:
                tb_bu[i] = max(0.4, float(v.mean()))
        tang = np.where(SF[:, 0] > 0, SF[:, 0] / tb_bu, 0.0)[idx]
        tang_b = np.where(SB[:, 0] > 0, SB[:, 0] / tb_bu, 0.0)[idx]
        giam = np.where(SF[:, 0] < 0, SF[:, 0], 0.0)[idx]
        giam_b = np.where(SB[:, 0] < 0, SB[:, 0], 0.0)[idx]
        dL = w_mat * (tang * bu + giam * np.clip((L0 - 4) / 40, 0, 1)) + w_than * (tang_b * bu + giam_b * np.clip((L0 - 4) / 40, 0, 1))
        SFab, SBab = SF.copy(), SB.copy()
        SFab[:, 0] = 0
        SBab[:, 0] = 0
        lab += w_mat[..., None] * SFab[idx] + w_than[..., None] * SBab[idx]
        lab[..., 0] += dL
    else:
        lab += w_mat[..., None] * SF[idx] + w_than[..., None] * SB[idx]

    # AI sáng da theo nền (nguyên tắc: người là chủ thể -> da phải tách khỏi nền). Mỗi người có độ sáng da đẹp theo
    # đối tượng (L_DEP); nền tối -> da sáng hơn nền ~8 L*; nền sáng (sảnh trắng) -> không đuổi theo nền mà giữ da ở
    # mức đẹp, tuỳ chọn hạ nhẹ nền cho tách lớp. Nâng cả người (da 100 %, tóc áo ~55 %), chừa vùng trắng sắp cháy.
    kn = np.array([q.get("da_sang_nen", 0) / 100 for q in qs] + [0], np.float32)
    if kn.max() > 0:
        nguoi = np.clip(mat_na_nguoi((1, 2, 3, 4, 5), W, H), 0, 1).astype(np.float32)
        nen = 1 - nguoi
        ys, xs = np.nonzero(nguoi > 0.5)
        L = lab[..., 0]
        if len(xs):
            pad = int(0.15 * max(H, W))
            vong = np.zeros_like(nen)
            vong[max(0, ys.min() - pad):ys.max() + pad, max(0, xs.min() - pad):xs.max() + pad] = 1
            chon_nen = (nen * vong) > 0.5
            L_nen = float(np.median(L[chon_nen])) if chon_nen.sum() > 500 else float(np.median(L[nen > 0.5])) if (nen > 0.5).any() else 60.0
            dL = np.zeros(n + 1, np.float32)
            dich_max = 0.0
            for i, (f, q) in enumerate(zip(mats, qs)):
                if not kn[i]:
                    continue
                loai = f.get("vai") or f.get("nhom") or ""
                dep = L_dep(loai)
                dich = dep if L_nen >= dep - 6 else min(82.0, max(dep, L_nen + 8))
                dich_max = max(dich_max, dich)
                hien = float(tb_mat[i][0] + SF[i][0])
                dL[i] = float(np.clip((dich - hien) * kn[i], -6, 16))
            if np.abs(dL).max() > 0:
                w = nguoi * (0.55 + 0.45 * np.clip(mf + mb, 0, 1))
                giu = np.clip((97 - L) / 20, 0, 1)                    # không đẩy váy trắng / vùng sáng tới cháy
                lab[..., 0] = L + dL[idx] * w * giu
            k_nen = max((q.get("da_sang_nen", 0) / 100 for q in qs if q.get("ha_nen")), default=0)
            if k_nen and L_nen > dich_max + 10:
                ha = min(6.0, (L_nen - dich_max - 10) * 0.4) * k_nen
                L = lab[..., 0]
                lab[..., 0] = L - ha * cv2.GaussianBlur(nen, (0, 0), max(2.0, max(H, W) * 0.004)) * np.clip((L - 20) / 30, 0, 1)

    fw = float(np.median([f["box"][2] for f in mats]))
    da = np.clip(mf + mb, 0, 1)
    # làm đều sắc độ (ửng đỏ, sạm) – chỉ trên kênh màu a*, b*
    for ten, m in (("deu_mat", mf), ("deu_than", mb * (1 - mf))):
        km = V[ten][idx] * m
        if km.max() > 0:
            s = max(2.0, fw * 0.10)
            for c in (1, 2):
                lab[..., c] += km * (_mo_chuan(lab[..., c], m, s) - lab[..., c])
    # xoá vết rám nắng: đốm sậm hơn da xung quanh -> nâng lên, màu về màu da xung quanh
    km = V["ram_nang"][idx] * da
    if km.max() > 0:
        s = max(3.0, fw * 0.12)
        L = lab[..., 0]
        tbL = _mo_chuan(L, da, s)
        d = np.clip(tbL - L - 1.0, 0, 18)
        lab[..., 0] += 0.85 * d * km
        for c in (1, 2):
            lab[..., c] += 0.6 * km * np.clip(d / 6, 0, 1) * (_mo_chuan(lab[..., c], da, s) - lab[..., c])
    # kết cấu: vân da, độ nét (vi tương phản), độ bóng, mềm mượt
    L = lab[..., 0]
    kv = V["van"][idx] * da
    if np.abs(kv).max() > 0:
        L += kv * (L - cv2.GaussianBlur(L, (0, 0), max(0.8, fw * 0.012)))
    kn = V["net"][idx] * da
    if kn.max() > 0:
        L += 0.7 * kn * (L - _mo_chuan(L, da, max(1.5, fw * 0.035)))
    kb = V["bong"][idx] * da
    if np.abs(kb).max() > 0:
        nen = _mo_chuan(L, da, max(3.0, fw * 0.08))
        sang = np.clip(L - nen, 0, None)
        L += np.where(kb > 0, 1.3, 0.85) * kb * sang
    km = V["mem"][idx] * da
    if km.max() > 0:
        L += km * (0.45 * (_mo_chuan(L, da, max(2.0, fw * 0.04)) - L) + 4.0 * (L / 100.0))
    lab[..., 0] = np.clip(L, 0, 100)
    return (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
