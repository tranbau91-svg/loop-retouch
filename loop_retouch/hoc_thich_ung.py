#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hoc_thich_ung.py – HỌC MÀU THÍCH ỨNG cho Loop Retouch: màu học từ 1 cặp ảnh áp được cho ảnh khác số người, khác da,
khác ánh sáng.

Lõi (hoc_tu_mau) học bảng màu 3D + một lượng "sáng da / hồng da" CỘNG ĐỀU cho mọi mặt, và chỉ cân sáng theo trung vị
cả ảnh. Ở đây học thêm:
  - ĐÍCH DA (L*, a*, b*) đo trên ảnh đã chỉnh, theo vai (cô dâu sáng nhất…) -> lúc áp, từng mặt được KÉO VỀ ĐÍCH
    (mặt tối nâng nhiều, mặt sáng sẵn nâng ít; chỉ kéo một phần + có giới hạn để giữ màu da thật) – xem da_ai.ap_da;
  - MÀU TRUNG TÍNH của ảnh gốc mẫu (vùng gần xám: tường, váy, áo) -> ảnh mới được cân trắng về đúng ánh sáng đó
    rồi mới áp bảng màu (đèn vàng / đèn trắng đều dùng chung một màu đã học);
  - ĐỘ SÁNG NỀN + DA của ảnh gốc mẫu đo ở vùng trung (bỏ váy trắng, đèn, vùng đen) -> cân sáng không bị váy trắng lừa;
  - VÙNG MÀU đã học (lưới 12³) -> ảnh mới có nhiều màu bảng chưa từng thấy thì tự giảm độ mạnh của bảng màu.
Cài sẵn cũ (không có hoc_thich_ung) chạy y như cũ.
"""
import json
import os

import cv2
import numpy as np

import da_ai as dai

THANH = [("hoc_thich_ung", 0), ("hoc_tt_co", 0), ("hoc_tt_a", 0), ("hoc_tt_b", 0), ("hoc_L_nen", 0), ("hoc_L_da", 0)]
O = 12                                  # số ô mỗi kênh của lưới vùng màu


def loc_trung(mats):
    """Bỏ mặt trùng (bộ tìm mặt chia ô hay trả 1 mặt 2 lần): giữ mặt lớn hơn khi 2 tâm gần nhau."""
    giu = []
    for f in sorted(mats, key=lambda f: -f["box"][2]):
        x, y, w, h = f["box"]
        cx, cy = x + w / 2, y + h / 2
        if all(np.hypot(cx - g["box"][0] - g["box"][2] / 2, cy - g["box"][1] - g["box"][3] / 2) > 0.6 * max(w, g["box"][2])
               for g in giu):
            giu.append(f)
    return sorted(giu, key=lambda f: f["box"][0])


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)


def trung_tinh(lab, buoc=4):
    """Màu (a*, b*) của vùng gần xám sáng – ước lượng màu ánh sáng. None nếu ảnh quá ít vùng trung tính."""
    x = lab[::buoc, ::buoc].reshape(-1, 3)
    c = np.hypot(x[:, 1], x[:, 2])
    k = (x[:, 0] > 45) & (x[:, 0] < 96) & (c < 14)
    if k.mean() < 0.015:
        return None
    return float(np.median(x[k, 1])), float(np.median(x[k, 2]))


def L_trung(lab, mats=(), buoc=4):
    """Độ sáng vùng trung của ảnh: bỏ vùng gần trắng (váy, đèn), gần đen và các mặt."""
    L = lab[..., 0].copy()
    for f in mats:
        x, y, w, h = [int(v) for v in f["box"]]
        L[max(0, y):y + h, max(0, x):x + w] = -1
    x = L[::buoc, ::buoc]
    x = x[(x > 10) & (x < 90)]
    return float(np.median(x)) if x.size > 500 else None


def _co_moc(f):
    """Mặt có điểm mốc: đo "2 má" theo khung mới tin được (mặt không mốc – ảnh cận cắt nửa mặt… – khung chỉ là ước
    lượng, vùng má dễ rơi xuống cằm / bóng cổ -> học sai đích da)."""
    return f.get("lm") is not None


def L_da(lab, mats):
    v = [m[0] for m in (dai.do_ma(lab, f) for f in mats if _co_moc(f)) if m is not None]
    return float(np.median(v)) if v else None


def _o(rgb):
    return np.clip((rgb * O).astype(np.int32), 0, O - 1)


def luoi_mau(bgr):
    """Ô màu (RGB 12³) mà ảnh gốc mẫu có – bảng màu chỉ học đúng ở các ô này (nới ra 1 ô xung quanh)."""
    x = _o(bgr[::3, ::3, ::-1].reshape(-1, 3).astype(np.float32) / 255)
    dem = np.zeros((O, O, O), np.int32)
    np.add.at(dem, (x[:, 0], x[:, 1], x[:, 2]), 1)
    co = dem >= max(3, x.shape[0] // 200000)
    for ax in range(3):
        co = co | np.roll(co, 1, ax) | np.roll(co, -1, ax)
    return co


def _vai(f):
    return f.get("vai") or f.get("nhom") or ""


def _cap_mat(g, m, mg, mm):
    """Ghép mặt ảnh gốc với mặt ảnh đã chỉnh (2 ảnh lệch khung vài %): căn bằng điểm đặc trưng rồi lấy mặt gần nhất."""
    s = cv2.SIFT_create(4000)
    xam = lambda x: cv2.createCLAHE(2.0, (8, 8)).apply(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY))
    k1, d1 = s.detectAndCompute(xam(g), None)
    k2, d2 = s.detectAndCompute(xam(m), None)
    if d1 is None or d2 is None:
        return []
    tot = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.75 * b.distance]
    if len(tot) < 40:
        return []
    Hh, _ = cv2.findHomography(np.float32([k1[a.queryIdx].pt for a in tot]), np.float32([k2[a.trainIdx].pt for a in tot]),
                               cv2.RANSAC, 3.0)
    if Hh is None:
        return []
    cap = []
    for i, f in enumerate(mg):
        x, y, w, h = f["box"]
        c = cv2.perspectiveTransform(np.float32([[[x + w / 2, y + h / 2]]]), Hh)[0, 0]
        d = [np.hypot(c[0] - e["box"][0] - e["box"][2] / 2, c[1] - e["box"][1] - e["box"][3] / 2) for e in mm]
        if d and min(d) < 0.5 * w:
            cap.append((i, int(np.argmin(d))))
    return cap


def _khop_keo(truoc, sau, dich):
    """Evoto dịch mỗi mặt: sau ≈ truoc + c + β·(dich − truoc). Học β (kéo về đích bao nhiêu) và c (cộng chung)."""
    X, Y = dich - truoc, sau - truoc
    if len(X) < 4 or np.var(X) < 1e-3:
        return None
    b = float(np.clip(np.cov(X, Y, bias=True)[0, 1] / np.var(X), 0, 1))
    return b, float(np.clip(Y.mean() - b * X.mean(), -8, 8))


def hoc_them(goc, mau, tim_mat, thu_nho, nhan_dien=None, nhom_tu_dong=None, ap_lut=None):
    """tim_mat(img, cỡ) -> mặt tìm trên img (cỡ đủ lớn: mặt ảnh nhóm ở 1800 px chỉ ~30 px, bộ tìm bỏ sót), toạ độ đã
    quy về ảnh thu nhỏ còn cạnh dài = cỡ. Đo những gì cần để áp thích ứng.
    Trả về (thông số thêm vào cài sẵn, báo cáo, lưới vùng màu)."""
    g, m = thu_nho(goc, 1800), thu_nho(mau, 1800)
    lg, lm = _lab(g), _lab(m)
    mm = loc_trung(tim_mat(mau, max(m.shape[:2])))
    mg = loc_trung(tim_mat(goc, max(g.shape[:2])))
    if nhan_dien and mm:
        try:
            for f, d in zip(mm, nhan_dien(m, mm)):
                if d:
                    f["vai"] = d.get("vai") or (nhom_tu_dong(d) if nhom_tu_dong else "")
        except Exception:
            pass
    p, bc = {"hoc_thich_ung": 100}, {"so_mat": len(mm)}
    tt = trung_tinh(lg)
    if tt:
        p["hoc_tt_co"], p["hoc_tt_a"], p["hoc_tt_b"] = 1, round(tt[0], 2), round(tt[1], 2)
        bc["tt_goc"] = [round(tt[0], 1), round(tt[1], 1)]
    Ln = L_trung(lg, mg)
    if Ln:
        p["hoc_L_nen"] = round(Ln, 2)
    Ld = L_da(lg, mg)
    if Ld:
        p["hoc_L_da"] = round(Ld, 2)
    do = [(dai.do_ma(lm, f), _vai(f)) for f in mm if _co_moc(f)]
    do = [(v, vai) for v, vai in do if v is not None]
    if do:
        L = np.median([v[0] - dai.lech_vai(vai) for v, vai in do])
        p.update({"da_hoc": 100, "da_hoc_L": round(float(L), 2), "da_hoc_a": round(float(np.median([v[1] for v, _ in do])), 2),
                  "da_hoc_b": round(float(np.median([v[2] for v, _ in do])), 2),
                  "sang_da": 0, "hong_da": 0})           # da theo đích thay cho lượng cộng đều của lõi
        bc["da_dich"] = [round(p["da_hoc_L"], 1), round(p["da_hoc_a"], 1), round(p["da_hoc_b"], 1)]
        bc["da_mat"] = len(do)
        bc["da_khoang"] = [round(float(min(v[0] for v, _ in do)), 1), round(float(max(v[0] for v, _ in do)), 1)]
        bc["vai"] = sorted({vai for _, vai in do if vai})
        # học Evoto kéo từng mặt về đích mạnh cỡ nào: so da ảnh gốc ĐÃ ÁP bảng màu với da ảnh đã chỉnh, cùng người
        if ap_lut is not None:
            try:
                la = _lab((np.clip(ap_lut(g[..., ::-1].astype(np.float32) / 255), 0, 1)[..., ::-1] * 255).astype(np.uint8))
                tr, sa, di = [], [], []
                for i, j in _cap_mat(g, m, mg, mm):
                    if not (_co_moc(mg[i]) and _co_moc(mm[j])):
                        continue
                    v0, v1 = dai.do_ma(la, mg[i]), dai.do_ma(lm, mm[j])
                    if v0 is not None and v1 is not None:
                        tr.append(v0)
                        sa.append(v1)
                        di.append([p["da_hoc_L"] + dai.lech_vai(_vai(mm[j])), p["da_hoc_a"], p["da_hoc_b"]])
                tr, sa, di = np.array(tr), np.array(sa), np.array(di)
                for c, ten in enumerate(("L", "a", "b")):
                    kq = _khop_keo(tr[:, c], sa[:, c], di[:, c]) if len(tr) else None
                    if kq:
                        p[f"da_keo_{ten}"], p[f"da_cong_{ten}"] = round(kq[0], 3), round(kq[1], 2)
                if all(f"da_keo_{c}" in p for c in "Lab"):
                    p["da_hoc_khop"] = 1
                    bc["da_keo"] = [round(p["da_keo_L"] * 100), round(p["da_cong_L"], 1), len(tr)]
            except Exception as e:
                bc["da_keo_loi"] = str(e)
    return p, bc, luoi_mau(g)


def ghi_them(thu_muc, ten, p_them, luoi):
    duong = os.path.join(thu_muc, ten + ".json")
    with open(duong, encoding="utf-8") as fh:
        p = json.load(fh)
    p.update(p_them)
    with open(duong, "w", encoding="utf-8") as fh:
        json.dump(p, fh, ensure_ascii=False, indent=2)
    np.save(os.path.join(thu_muc, ten + ".vung.npy"), np.packbits(luoi.ravel()))


_LUOI = {}
_BC = {}


def doc_bao_cao(thu_muc, lut):
    """Báo cáo học của bảng màu (trong <tên>.json cùng tên .cube) – cài sẵn học bản cũ vẫn có màu trung tính ảnh gốc."""
    duong = os.path.join(thu_muc, lut[:-5] + ".json")
    try:
        t = os.path.getmtime(duong)
        if _BC.get(duong, (None,))[0] != t:
            with open(duong, encoding="utf-8") as fh:
                _BC[duong] = (t, json.load(fh).get("bao_cao_mau") or {})
        return _BC[duong][1]
    except (OSError, ValueError):
        return {}


def tt_mau(p, thu_muc):
    """Màu trung tính (a*, b*) của ảnh gốc mẫu: học bản mới, hoặc lấy từ báo cáo học bản cũ. None nếu không có."""
    if p.get("hoc_tt_co"):
        return p["hoc_tt_a"], p["hoc_tt_b"]
    bc = doc_bao_cao(thu_muc, p["lut"])
    a, b = bc.get("trung_tinh_a"), bc.get("trung_tinh_b")
    return (float(a[0]), float(b[0])) if a and b else None


def doc_luoi(thu_muc, lut):
    duong = os.path.join(thu_muc, lut[:-5] + ".vung.npy")
    try:
        t = os.path.getmtime(duong)
    except OSError:
        return None
    if _LUOI.get(duong, (None,))[0] != t:
        _LUOI[duong] = (t, np.unpackbits(np.load(duong))[:O ** 3].reshape(O, O, O).astype(bool))
    return _LUOI[duong][1]


def _lin(x):
    return np.clip(x, 0, 1) ** 2.2


def _gian_trang(a0, b0, a1, b1):
    """Hệ số nhân RGB tuyến tính đưa màu xám ánh (a0,b0) về (a1,b1), giữ độ sáng."""
    c = np.array([[[70, a0, b0]], [[70, a1, b1]]], np.float32)
    rgb = _lin(cv2.cvtColor(c, cv2.COLOR_LAB2RGB).reshape(2, 3))
    k = rgb[1] / np.maximum(rgb[0], 1e-4)
    k /= (0.2126 * k[0] + 0.7152 * k[1] + 0.0722 * k[2])
    return np.clip(k, 0.7, 1.4)


def _bang_nhan(he_so):
    """Bảng tra 256 mức (BGR) cho phép nhân hệ số RGB trong không gian tuyến tính – áp bằng cv2.LUT, nhanh hơn
    hẳn lũy thừa 2,2 trên từng điểm ảnh."""
    v = (np.arange(256, dtype=np.float32) / 255) ** 2.2
    bgr = np.asarray(he_so, np.float32)[::-1]
    return (np.clip(v[:, None] * bgr[None, :], 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8).reshape(1, 256, 3)


def thich_ung(img, p, thu_muc, mats=()):
    """Cân trắng + cân sáng ảnh mới về giống ảnh gốc mẫu, đo độ khác vùng màu.
    Mọi phép đo làm trên ảnh thu nhỏ ~600 px (cỡ xem nào cũng ra cùng hệ số, giống lúc xuất ảnh), áp bằng bảng tra.
    img BGR uint8 -> (ảnh BGR uint8, hệ số độ mạnh bảng màu 0.5..1, ghi chú)."""
    k = float(p.get("hoc_thich_ung", 0)) / 100
    H, W = img.shape[:2]
    s = min(1.0, 600 / max(H, W))
    nho = cv2.resize(img, (max(1, round(W * s)), max(1, round(H * s))), interpolation=cv2.INTER_AREA) if s < 1 else img
    mats = [{"box": [v * s for v in f["box"]]} for f in (mats or [])
            if f["box"][0] + f["box"][2] <= W * 1.02 and f["box"][1] + f["box"][3] <= H * 1.02]
    lab = _lab(nho)
    he = np.ones(3, np.float32)                      # hệ số nhân RGB tuyến tính
    ghi = []
    # 1. cân trắng
    tt, mau = trung_tinh(lab, 1), tt_mau(p, thu_muc)
    if not p.get("hoc_L_nen"):
        ghi.append("cài sẵn học bản cũ: chỉ cân trắng – học lại để có đủ thích ứng" if mau else
                   "cài sẵn chưa có dữ liệu thích ứng – hãy học lại cặp ảnh")
    if tt is None and mau:
        ghi.append("ảnh không có vùng trung tính, bỏ qua cân trắng")
    if tt and mau:
        da, db = (np.clip(np.array([mau[0] - tt[0], mau[1] - tt[1]]), -8, 8) * k * 0.85)
        if np.hypot(da, db) > 1.0:
            he = he * _gian_trang(tt[0], tt[1], tt[0] + da, tt[1] + db).astype(np.float32)
            ghi.append(f"cân trắng a{da:+.1f} b{db:+.1f}")
    # 2. cân sáng: vùng trung (bỏ váy trắng, đèn) + da mặt nếu có
    if p.get("hoc_L_nen"):
        Y = lambda L: ((L + 16) / 116) ** 3
        if (he != 1).any():
            lab = _lab(cv2.LUT(nho, _bang_nhan(he)))
        hs = []
        Ln = L_trung(lab, mats, 1)
        if Ln:
            hs.append(np.log(Y(p["hoc_L_nen"]) / Y(Ln)))
        Ld = L_da(lab, mats) if mats and p.get("hoc_L_da") else None
        if Ld:
            hs.append(np.log(Y(p["hoc_L_da"]) / Y(Ld)))
        if hs:
            g = float(np.clip(np.exp(np.mean(hs) * k), 0.6, 1.7))
            if abs(g - 1) > 0.03:
                he = he * g
                ghi.append(f"cân sáng {np.log2(g):+.2f} EV")
    doi = bool((np.abs(he - 1) > 1e-4).any())
    bang = _bang_nhan(he) if doi else None
    # 3. vùng màu chưa học -> giảm độ mạnh bảng màu
    muc = 1.0
    luoi = doc_luoi(thu_muc, p["lut"])
    if luoi is not None:
        f = (cv2.LUT(nho, bang) if doi else nho)[..., ::-1].astype(np.float32) / 255
        x = _o(f[::2, ::2].reshape(-1, 3))
        la = float(1 - luoi[x[:, 0], x[:, 1], x[:, 2]].mean())
        if la > 0.08:
            muc = float(np.clip(1 - (la - 0.08) * 1.2 * k, 0.5, 1))
            ghi.append(f"ảnh khác mẫu {la * 100:.0f}% → áp {muc * 100:.0f}%")
    return (cv2.LUT(img, bang) if doi else img), muc, ", ".join(ghi)
