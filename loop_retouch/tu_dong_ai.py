#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tu_dong_ai.py – AI TỰ CHỈNH TOÀN BỘ theo tình huống ảnh (màu nền theo cài sẵn đã chọn + da, khối, dáng, mắt…).

Kinh nghiệm đúc kết (mỗi dòng là một quy tắc trong de_xuat()):
  Loại khung   cận mặt (mặt > 12 % bề ngang) · bán thân (5–12 %) · nhóm (< 5 % hoặc ≥ 5 mặt) · không người.
    - Nhóm đông: mặt nhỏ -> làm mịn / khối giảm (~60–70 %), không chỉnh mắt, răng, tóc gãy (không thấy, dễ bết).
    - Cận mặt: đủ chi tiết -> xoá mụn, khối, tóc gãy, mắt, răng đầy đủ; làm nét nhẹ hơn (không làm sần da).
    - Không người: chỉ màu, sáng, nét, nhiễu.
  Sáng        đo da mặt SAU khi áp màu (vòng kín: thử -> đo -> chỉnh lại) về ~65 L* (cận mặt ~67) – giống mặt bằng
              Evoto; ảnh ngược sáng (nền sáng hơn da > 18) chỉ nâng nửa bằng phơi sáng, nửa bằng vùng tối, giữ vùng
              sáng; da tối tự nhiên (sắc độ cao) không bị tẩy trắng (đích không vượt mức đẹp theo vai).
  Cháy / đen  vùng cháy > 0,4 % -> giữ chi tiết vùng cháy (váy cưới, mặt flash); chân đen bị nâng (p5 > 13) mà
              không có vùng đen -> hạ điểm đen cho ảnh có chiều sâu (ảnh của phần mềm hay bị "phẳng").
  Nét / nhiễu ảnh nhóm làm nét mạnh hơn (mặt nạ chỉ cạnh), cận mặt nhẹ; nhiễu cao (ISO, ảnh tối) -> khử nhiễu giữ
              cạnh + nhiễu màu, khi đó bớt làm nét.
  Đen trắng   sắc độ rất thấp -> bỏ mọi chỉnh màu da / trang điểm.
  Da          hồ sơ theo vai (cô dâu mịn, sáng; chú rể / nam giữ kết cấu, lì; lớn tuổi mềm nếp nhăn; trẻ em rất nhẹ);
              ≥ 3 người -> đồng bộ màu da; mặt sáng vượt (trang điểm đậm, flash) -> hài hoà mặt sáng.
  Khối        theo gợi ý tạo khối (dáng mặt, ánh sáng sẵn có, da loang), nhân theo loại khung.
  Thẩm mỹ     cô dâu / nữ trán dài (tỉ lệ > 0,95) -> AI cân 3 phần mặt; cô dâu mặt tròn, không phải ảnh nhóm ->
              thon mặt nhẹ; da mặt xám (a* thấp, phấn dày) -> má hồng nhẹ.
  Dáng        chỉ khi thấy thân: toàn thân -> AI dáng theo vai; nửa người -> một nửa; cận mặt -> không. Luôn bật bảo
              vệ nền & người bên cạnh; người nghiêng tự giảm ép ngang.
  Hàng loạt   phơi sáng của các ảnh cùng cảnh (ảnh liền nhau giống nhau) kéo về trung vị cảnh -> cả bộ đều tay.
"""
import cv2
import numpy as np

# hồ sơ da / mắt / khối theo vai (giống nút "AI theo đối tượng" ở giao diện)
# Da: "AI da kiểu EVOTO" (lọc nhiễu giữ vân + nét mắt/mi/mày/môi, học từ 21 cặp mặt S52) + xoá nốt. KHÔNG dùng "đồng nhất
# màu da" (xoá phấn má) và mịn da kiểu cũ (làm mềm cấu trúc da) – hai thứ khiến bản trước bị chấm 0–5/10.
HO_SO = {
    "co_dau": {"da_evoto": 100, "xoa_mun": 65, "xoa_nhan_da": 15, "quang_tham": 35, "do_bong": 10, "da_mem": 20, "mat_sang": 25,
               "trang_rang": 25, "da_sang_nen": 35, "hh_mat": 50},
    "chu_re": {"da_evoto": 100, "xoa_mun": 60, "quang_tham": 30, "do_bong": -40, "ket_cau_van": 10,
               "da_sang_nen": 25, "hh_mat": 30},
    "nu": {"da_evoto": 100, "xoa_mun": 55, "quang_tham": 30, "do_bong": 5, "da_sang_nen": 30, "hh_mat": 35},
    "nam": {"da_evoto": 90, "xoa_mun": 50, "do_bong": -35, "ket_cau_van": 5, "da_sang_nen": 25, "hh_mat": 25},
    "tre_em": {"da_evoto": 40, "xoa_mun": 15, "da_sang_nen": 30},
    "nu_lon": {"da_evoto": 100, "xoa_nhan_da": 40, "xoa_mun": 45, "quang_tham": 45, "do_bong": -10, "da_sang_nen": 25, "hh_mat": 35},
    "nam_lon": {"da_evoto": 90, "xoa_nhan_da": 30, "xoa_mun": 40, "quang_tham": 35, "do_bong": -30, "da_sang_nen": 20,
                "hh_mat": 25, "che_hoi": 30},
    "tat_ca": {"da_evoto": 80, "xoa_mun": 45, "quang_tham": 25, "da_sang_nen": 25},
}
DANG = {"co_dau": 45, "nu": 35, "nu_lon": 22, "chu_re": 35, "nam": 30, "nam_lon": 20, "tre_em": 0, "tat_ca": 20}
_MIN = ("da_evoto", "min_da", "xoa_mun", "xoa_nhan_da", "deu_mat", "quang_tham", "da_mem")       # thông số làm mịn: giảm ở ảnh nhóm
_NU = ("co_dau", "nu", "nu_lon", "cap_doi")


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)


def loai_khung(img, mats):
    W = img.shape[1]
    ds = [f for f in mats if f.get("box") is not None]
    if not ds:
        return "khong_nguoi", 0.0
    fr = max(f["box"][2] for f in ds) / W
    if fr > 0.12 and len(ds) <= 3:
        return "can_mat", fr
    if fr > 0.05 and len(ds) < 5:
        return "ban_than", fr
    return "nhom", fr


def do_da(out, mats):
    """Độ sáng da mặt (trung vị má, nặng theo cỡ mặt) và từng mặt [(f, L, a, b)]."""
    lab = _lab(out)
    import da_ai as dai
    ds = []
    for f in mats:
        if f["box"][2] < 10:
            continue
        m = dai.do_ma(lab, f)
        if m is not None:
            ds.append((f, float(m[0]), float(m[1]), float(m[2])))
    if not ds:
        return None, ds
    w = np.array([f["box"][2] for f, *_ in ds], float)
    L = np.array([x[1] for x in ds])
    o = np.argsort(L)
    c = np.cumsum(w[o]) / w.sum()
    return float(L[o][np.searchsorted(c, 0.5)]), ds


def mat_chay(out, mats):
    """Tỉ lệ điểm cháy (L* > 94) trong lõi từng khuôn mặt."""
    H, W = out.shape[:2]
    kq = []
    for f in mats:
        x, y, w, h = [int(v) for v in f["box"]]
        o = out[max(0, y + h // 5):min(H, y + h - h // 6), max(0, x + w // 5):min(W, x + w - w // 5)]
        kq.append(float((_lab(o)[..., 0] > 94).mean()) if o.size else 0.0)
    return kq


def do_nen(out, mats):
    """Độ sáng nền quanh người (trừ khung mặt) – để nhận ảnh ngược sáng / flash."""
    H, W = out.shape[:2]
    L = _lab(cv2.resize(out, (W // 4, H // 4), interpolation=cv2.INTER_AREA))[..., 0]
    mk = np.ones_like(L, bool)
    for f in mats:
        x, y, w, h = [int(v / 4) for v in f["box"]]
        mk[max(0, y - h):y + 4 * h, max(0, x - w):x + 2 * w] = False
    return float(np.median(L[mk])) if mk.any() else float(np.median(L))


def do_nhieu(img):
    """Độ nhiễu ước lượng (σ L*) ở vùng phẳng tối-trung."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hp = g - cv2.GaussianBlur(g, (0, 0), 1.2)
    gx = cv2.Sobel(cv2.GaussianBlur(g, (0, 0), 2), cv2.CV_32F, 1, 1)
    phang = (np.abs(gx) < 2) & (g > 25) & (g < 140)
    return float(np.median(np.abs(hp[phang])) * 1.48) if phang.sum() > 500 else 0.0


def thong_ke(out):
    x = out[::2, ::2]
    L = _lab(x)[..., 0]
    hsv = cv2.cvtColor(x, cv2.COLOR_BGR2HSV)
    return {"chay": float((x.max(2) >= 254).mean() * 100), "den": float((x.max(2) <= 6).mean() * 100),
            "p5": float(np.percentile(L, 5)), "p95": float(np.percentile(L, 95)), "sac": float(np.hypot(*(_lab(x)[..., 1:].reshape(-1, 2).T)).mean()),
            "bh": float(hsv[..., 1].mean())}


def de_xuat(nho, mats, base, chinh, nhom_cua, goi_y_khoi, hh, tmm_do, phan_vung, giu_mau=False):
    """nho: ảnh thu nhỏ (~1000 px) gốc; mats: mặt ở cỡ 'nho'; base: thông số nền (cài sẵn đã chọn).
    chinh(img, mats, ts) -> ảnh đã chỉnh. Trả về (ts mới, ghi chú [chuỗi], số liệu)."""
    ts = dict(base)
    ghi = []
    kieu, fr = loai_khung(nho, mats)
    ghi.append({"can_mat": "cận mặt", "ban_than": "bán thân", "nhom": "ảnh nhóm", "khong_nguoi": "không người"}[kieu])
    he_min = {"can_mat": 1.0, "ban_than": 0.9, "nhom": 0.7, "khong_nguoi": 0}[kieu]
    he_khoi = {"can_mat": 1.0, "ban_than": 0.85, "nhom": 0.6, "khong_nguoi": 0}[kieu]
    # ---- 1. sáng: vòng kín trên ảnh đã áp màu ----
    out = chinh(nho, mats, ts)
    tk0 = thong_ke(out)
    den_trang = tk0["sac"] < 3
    if den_trang:
        ghi.append("ảnh đen trắng – bỏ chỉnh màu da")
    W0 = nho.shape[1]
    Ls, ds = do_da(out, [f for f in mats if f["box"][2] >= 0.025 * W0])     # mặt quá nhỏ: đo không tin được
    dEV = 0.0
    if giu_mau:
        Ls = None                         # màu / sáng đã khớp ảnh mẫu (3 bước) – không tự đổi sáng nữa
        ghi.append("sáng theo ảnh mẫu")
    elif Ls is None:
        ghi.append("không đo được da – giữ sáng theo cài sẵn")
    if Ls is not None:
        # dải đẹp 63–70 L*: trong dải thì giữ. Tối hơn -> nâng về 65 (67 cận mặt). Sáng hơn -> CHỈ hạ toàn ảnh khi cảnh
        # tối (sân khấu, đèn rọi mặt); sảnh sáng mà hạ thì màu trắng xỉn, ảnh nhạt -> để hài hoà mặt sáng lo từng mặt
        lo, hi = 63.0, 70.0
        dich = (67.0 if kieu == "can_mat" else 65.0) if Ls < lo else (hi if Ls > hi else Ls)
        if Ls > hi and tk0["p95"] >= 82:
            dich = Ls
            ghi.append(f"da sáng {Ls:.0f} L* trong sảnh sáng – không hạ cả ảnh, hạ từng mặt")
        nen = do_nen(out, mats)
        nguoc = nen - Ls > 18
        if nguoc:
            # ngược sáng / nắng gắt: AI cân sáng cục bộ (tone-map HDR giữ cạnh) thay cho kéo Vùng tối cả ảnh – cách cũ
            # làm cả ảnh xám phẳng (kiểm thử S52 P1463673, P1441909)
            ghi.append("ngược sáng – AI cân sáng cục bộ: nâng vùng tối, giữ trắng & tương phản")
            ts["hdr_ai"] = float(max(ts.get("hdr_ai", 0), 55))
            ts["vung_toi"] = float(np.clip(ts.get("vung_toi", 0) + 5, -100, 100))
        if tk0["chay"] > 3 and dich > Ls:                                  # đã cháy nhiều: nâng ít, nhờ cân sáng cục bộ
            dich = Ls + min(dich - Ls, 2.0)
            ts["hdr_ai"] = float(max(ts.get("hdr_ai", 0), 40))
        if abs(dich - Ls) > 1.0:
            ev0 = float(ts.get("phoi_sang", 0))
            thu = float(np.clip((dich - Ls) / 13 * (0.5 if nguoc else 1.0), -0.4, 0.5))
            o2 = chinh(nho, mats, dict(ts, phoi_sang=ev0 + thu))
            L2, _ = do_da(o2, mats)
            if L2 is not None and abs(L2 - Ls) > 0.3:                   # nội suy lại theo đo thật
                thu = float(np.clip(thu * (dich - Ls) * (0.5 if nguoc else 1.0) / (L2 - Ls), -0.5, 0.6))
            # không được làm cháy thêm mặt nào (mặt đang được đèn rọi trong khi các mặt khác tối)
            c0 = mat_chay(out, mats)
            for _ in range(3):
                if thu <= 0:
                    break
                c1 = mat_chay(chinh(nho, mats, dict(ts, phoi_sang=ev0 + thu)), mats)
                if max([b - a for a, b in zip(c0, c1)] or [0]) <= 0.02:
                    break
                thu *= 0.5
                ghi.append("giảm mức nâng sáng để không cháy mặt")
            dEV = thu
            ts["phoi_sang"] = round(ev0 + thu, 2)
            ghi.append(f"da {Ls:.0f} → {dich:.0f} L* (phơi sáng {thu:+.2f} EV)")
    # ---- 2. cháy / chân đen / nét / nhiễu ----
    out = chinh(nho, mats, ts) if dEV else out
    tk1 = thong_ke(out)
    if tk1["chay"] > 0.4:
        ts["giu_sang"] = float(min(75, 30 + tk1["chay"] * 12))
        ghi.append(f"cháy {tk1['chay']:.1f} % → giữ chi tiết vùng sáng {ts['giu_sang']:.0f}")
    nhieu = do_nhieu(nho)
    net = {"can_mat": 18, "ban_than": 25, "nhom": 32, "khong_nguoi": 30}[kieu]
    if nhieu > 4.5:
        ts["kn_canh"] = float(min(45, 10 + nhieu * 6))
        ts["giam_nhieu_mau"] = 40.0
        net *= 0.6
        ghi.append(f"ảnh nhiễu (σ {nhieu:.1f}) → khử nhiễu, bớt làm nét")
    if not ts.get("do_sac_net"):
        ts["do_sac_net"], ts["net_nguong"] = float(round(net)), 35.0
    if kieu == "khong_nguoi" or not mats:
        return ts, ghi, {"kieu": kieu, "dEV": dEV}
    # ---- 3. theo nhóm người ----
    H, W = nho.shape[:2]
    theo = {}
    for f in mats:
        theo.setdefault(nhom_cua(f), []).append(f)
    try:
        hh_do = hh.do(out, mats, *phan_vung["hh"])
    except Exception:
        hh_do = [None] * len(mats)
    try:
        khoi = goi_y_khoi(out, mats) or {}
    except Exception:
        khoi = {}
    nhom = dict(ts.get("nhom") or {})
    da_ds = {id(f): (L, a, b) for f, L, a, b in ds}
    chay_mat = dict(zip(map(id, mats), mat_chay(out, mats)))
    for g, fs in theo.items():
        vai = [f.get("vai") or f.get("nhom") or g for f in fs]
        loai = max(set(vai), key=vai.count)
        loai = loai if loai in HO_SO else (g if g in HO_SO else "tat_ca")
        r = {k: (v * he_min if k in _MIN else v) for k, v in HO_SO[loai].items()}
        if kieu == "nhom":
            for k in ("mat_sang", "trang_rang", "moi_do"):
                r.pop(k, None)
        if den_trang:
            for k in ("da_sang_nen", "hh_mat", "moi_do"):
                r.pop(k, None)
        # hài hoà mặt sáng: mức theo mặt sáng vượt nhiều nhất của nhóm
        ha = [hh.muc_ha(mats.index(f), hh_do, mats, 1.0) for f in fs if hh_do[mats.index(f)] is not None]
        if ha and min(ha) < -2 and not den_trang:
            r["hh_mat"] = float(min(85, 50 + 4 * -min(ha)))
        # mặt đã cháy (đèn rọi, flash gần): không làm sáng da theo nền nữa, hài hoà mặt sáng (chỉ chỗ còn chi tiết)
        if max(chay_mat.get(id(f), 0) for f in fs) > 0.03:
            r["da_sang_nen"] = 0
            r["hh_mat"] = max(r.get("hh_mat", 0), 60)
            ghi.append(f"{g}: mặt bị cháy → tắt làm sáng da, hài hoà mặt sáng")
        # khối
        if g in khoi:
            for k, v in khoi[g]["ts"].items():
                r[k] = v if k in ("khoi_kieu", "khoi_huong") else round(v * he_khoi)
        lon = [f for f in fs if f["box"][2] >= 0.035 * W]
        if loai in _NU and lon and kieu != "nhom":
            # thẩm mỹ: trán dài -> cân 3 phần mặt; mặt tròn -> thon nhẹ; da xám (phấn dày) -> má hồng nhẹ
            tl = []
            for f in lon:
                try:
                    d = tmm_do(nho, f)
                    if d["co_toc"]:
                        tl.append(d["tren"] / max(d["giua"], 1))
                except Exception:
                    pass
            if tl and np.median(tl) > 0.95:
                r["ty_le_mat"] = 60
            if loai == "co_dau" and g in khoi and khoi[g]["do"]["ty"] >= 0.86:
                r["thon_mat"] = 12
            a_mat = [da_ds[id(f)][1] for f in lon if id(f) in da_ds]
            if loai == "co_dau" and a_mat and np.median(a_mat) < 13 and not den_trang:
                r.update(ma_hong=15, ma_hong_kieu=0)
            if loai == "co_dau":
                r["don_toc"] = 30
        # dáng: chỉ khi thấy thân
        thay = []
        for f in fs:
            x, y, w, h = f["box"]
            thay.append(1.0 if y + 5.5 * h < H else 0.5 if y + 2.4 * h < H else 0.0)
        mdang = DANG.get(loai, 20) * float(np.median(thay))
        if kieu == "can_mat":
            mdang = 0
        if mdang:
            r.update(ai_dang=round(mdang), ai_kieu=0)
        c = dict(nhom.get(g) or {"tong": 100, "rieng": {}})
        c["rieng"] = dict(c.get("rieng") or {}, **{k: float(v) for k, v in r.items()})
        nhom[g] = c
    # AI phục hồi khuôn mặt (GFPGAN) LUÔN TẮT mặc định – AI tự chỉnh không tự bật (người dùng yêu cầu 01/12/2026: chậm,
    # và là quyết định của người chỉnh). Chỉ gợi ý khi có mặt nhỏ; bật tay ở thẻ Da nếu muốn (mức 40, tối đa 8 mặt ưu tiên).
    if kieu in ("nhom", "ban_than") and any(f["box"][2] < 0.075 * max(nho.shape[:2]) for f in mats if f.get("lm") is not None):
        ghi.append("mặt nhỏ – có thể bật AI phục hồi khuôn mặt ở thẻ Da (đang tắt)")
    ts["nhom"] = nhom
    # chân đen: sau khi làm sáng người (vest đen, tóc bị nâng theo) -> đo lại, hạ điểm đen cho ảnh có chiều sâu
    tk2 = thong_ke(chinh(nho, mats, ts))
    if tk2["p5"] > max(8.5, tk1["p5"] + 0.6) and tk2["den"] < 1.0:
        ts["mau_den"] = float(np.clip(ts.get("mau_den", 0) - min(20, 4 * (tk2["p5"] - min(tk1["p5"], 8.5)) + 4), -100, 100))
        ghi.append("chân đen bị nâng → hạ điểm đen cho có chiều sâu")
    if len(mats) >= 3 and not den_trang:
        ts["dong_bo_nhieu"] = 60.0
    if any((c.get("rieng") or {}).get("ai_dang") for c in nhom.values()):
        ts["dang_giu_nen"], ts["dang_mem"] = 80.0, 100.0
    ghi.append("chỉnh theo nhóm: " + ", ".join(sorted(nhom)))
    return ts, ghi, {"kieu": kieu, "dEV": dEV, "so_mat": len(mats)}


def chu_ky_canh(nho):
    """Dấu vân cảnh để gom ảnh cùng cảnh: Lab trung bình 4×4 ô."""
    x = cv2.resize(_lab(nho), (4, 4), interpolation=cv2.INTER_AREA)
    return x.reshape(-1)


def lam_deu_canh(kq, nguong=9.0):
    """kq: [(khoá, chu_ky, dEV, ts)] theo thứ tự ảnh. Ảnh liền nhau cùng cảnh -> phơi sáng kéo 50 % về trung vị cảnh."""
    canh, cur = [], []
    for i, x in enumerate(kq):
        if cur and np.abs(x[1] - kq[cur[-1]][1]).mean() > nguong:
            canh.append(cur)
            cur = []
        cur.append(i)
    if cur:
        canh.append(cur)
    for c in canh:
        if len(c) < 2:
            continue
        tv = float(np.median([kq[i][2] for i in c]))
        for i in c:
            ts = kq[i][3]
            if "phoi_sang" in ts:
                ts["phoi_sang"] = round(float(ts["phoi_sang"]) - kq[i][2] + 0.5 * kq[i][2] + 0.5 * tv, 2)
    return canh
