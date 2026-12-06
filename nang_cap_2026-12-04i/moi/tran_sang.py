#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tran_sang.py – [MAU-02] KÉO VÙNG CHÁY VỀ NGƯỠNG CHO PHÉP (chạy SAU mọi bước: màu, da, chân dung, trước cắt xoay).

Vấn đề: màu học / mượn từ ảnh khác áp lên ảnh sáng hơn đẩy mặt, áo trắng, khăn bàn lên trắng xoá (DSC06478: mặt
20–41 % điểm ảnh >= 250, ảnh gốc 0 %). "Hạ vùng cháy" cũ chạy ngay sau bước màu nên các bước da / chân dung sau đó
lại đẩy sáng lên.
Cách làm (giống Highlights của Lightroom nhưng có trần): tách độ sáng L* thành NỀN (lọc giữ cạnh, không loang viền)
+ CHI TIẾT. Nền vượt điểm gối được uốn mềm, tiến dần về NGƯỠNG nhưng không vượt; chi tiết (vân vải, tóc, da) giữ nguyên
-> vùng sáng vẫn sáng nhất ảnh, có chi tiết, không trắng xoá. Màu a*, b* giữ nguyên. Không có vùng vượt gối thì ảnh
y nguyên (không tốn thời gian).
"""
import os
import cv2
import numpy as np

# (khoá, nhãn, min, max, mặc định)
THANH = [("tran_sang", "Kéo vùng cháy về ngưỡng (0 = tắt)", 0, 100, 0),
         ("tran_nguong", "Ngưỡng sáng cho phép (L*)", 80, 100, 94)]
# [MAU-04] ngược lại cho ảnh tối: nền tối dưới gối (ngưỡng + 16) được nâng mềm, tiệm cận ngưỡng tối (không thấp hơn)
THANH_TOI = [("toi_sang", "Nâng vùng tối lên ngưỡng (0 = tắt)", 0, 100, 0),
             ("toi_nguong", "Ngưỡng tối tối thiểu (L*)", 0, 40, 18)]
MAC_DINH = {k: md for k, _, _, _, md in THANH + THANH_TOI}
GOI = 16          # điểm gối nằm dưới ngưỡng bao nhiêu L* (bắt đầu uốn từ đây)


def ty_le_chay(bgr, muc=250):
    """% điểm ảnh có kênh >= muc (đo / báo cáo)."""
    x = bgr[::2, ::2]
    return float((x.max(2) >= muc).mean() * 100)


def _uon(b, goi, tran):
    """Nền b (L*) -> nền mới: dưới gối giữ nguyên; trên gối uốn mềm, tiệm cận 'tran' (liên tục cả độ dốc tại gối)."""
    d = tran - goi
    x = np.maximum(b - goi, 0) / d
    return np.where(b > goi, goi + d * np.tanh(x), b)


def _nang(b, goi, san):
    """[MAU-04] Ngược của _uon cho vùng tối: trên gối giữ nguyên; dưới gối nâng mềm, tiệm cận 'san' từ trên."""
    d = goi - san
    x = np.maximum(goi - b, 0) / d
    return np.where(b < goi, goi - d * np.tanh(x), b)


def ap(bgr, p):
    """bgr uint8. p: thông số (tran_sang 0..100, tran_nguong L*; toi_sang 0..100, toi_nguong L*). Trả ảnh mới hoặc
    chính bgr. Chỉ bật tran_sang thì kết quả y hệt bản MAU-02."""
    s = float(p.get("tran_sang", 0) or 0) / 100
    st = float(p.get("toi_sang", 0) or 0) / 100            # [MAU-04]
    if (s <= 0 and st <= 0) or bgr is None or bgr.ndim != 3:
        return bgr
    tran = float(p.get("tran_nguong", MAC_DINH["tran_nguong"]) or MAC_DINH["tran_nguong"])
    tran = min(100.0, max(60.0, tran))
    goi = tran - GOI
    san = min(40.0, max(0.0, float(p.get("toi_nguong", MAC_DINH["toi_nguong"]) or 0)))
    goi_t = san + GOI
    H, W = bgr.shape[:2]
    # 1. tìm nhanh trên ảnh nhỏ: không có nền nào vượt gối thì thôi
    r = max(1, int(round(max(H, W) / 700)))
    nho = cv2.resize(bgr, (max(8, W // r), max(8, H // r)), interpolation=cv2.INTER_AREA) if r > 1 else bgr
    Ln = cv2.cvtColor(nho.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
    rad = max(2, int(max(Ln.shape) / 90))                     # ~1 % cạnh dài: nền đủ to để giữ chi tiết (vân, tóc)
    bn = cv2.ximgproc.guidedFilter(Ln, Ln, rad, 4.0)          # lọc giữ cạnh: áo trắng cạnh vest đen không loang
    co_tran = s > 0 and float(bn.max()) > goi
    co_toi = st > 0 and float(bn.min()) < goi_t
    if not co_tran and not co_toi:
        return bgr
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L = lab[..., 0]

    def ve_co_that(dn):
        # 2. đưa phần đổi về cỡ thật, bám cạnh theo độ sáng ảnh thật (không viền)
        d = cv2.resize(dn, (W, H), interpolation=cv2.INTER_LINEAR) if r > 1 else dn
        if r > 1:
            d = cv2.ximgproc.guidedFilter(L, d.astype(np.float32), max(2, rad * r // 2), 4.0)
        return d
    d = None
    if co_tran:
        d = np.minimum(ve_co_that((_uon(bn, goi, tran) - bn) * s), 0)        # phần hạ (<= 0)
        if float(d.min()) > -0.05:
            d = None
    if co_toi:
        dt = np.maximum(ve_co_that((_nang(bn, goi_t, san) - bn) * st), 0)   # [MAU-04] phần nâng (>= 0)
        if float(dt.max()) >= 0.05:
            d = dt if d is None else d + dt
    if d is None:
        return bgr
    lab[..., 0] = np.clip(L + d, 0, 100)
    out = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    out = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
    m = np.abs(d) > 0.05                                       # ngoài vùng đổi: giữ đúng từng điểm ảnh cũ
    return np.where(m[..., None], out, bgr)


# ===================== [MAU-03] TÌM ẢNH CHÁY TRONG DỰ ÁN + ÁP HÀNG LOẠT =====================
# Đo trên RAW giải mã nhỏ (~1/10, cùng bộ giải mã macOS của Loop) + đúng thông số đã chỉnh, KHÔNG tính bước mặt:
# 12 ảnh PHUC 2 khớp ảnh thật 1600 px (DSC06478: 3,86 % / thật 4,76 %). Ảnh JPEG nhúng KHÔNG dùng được (báo sai: DSC06368
# 3,5 % / thật 0 %). Chỉ xét ảnh ĐÃ CHỈNH (có phiên) – ảnh chưa chỉnh không bị Loop làm cháy.
import threading
import time

NGUONG_254, NGUONG_250 = 1.0, 4.0      # % điểm ảnh >= 254 / >= 250: vượt một trong hai -> đưa vào danh sách
TT = {"dang": False, "dung": False, "xong": 0, "tong": 0, "ds": [], "buoc": "", "luc": 0.0}
_KHOA = threading.Lock()


def do_chay(bgr):
    mx = bgr.max(2)
    return round(float((mx >= 254).mean() * 100), 2), round(float((mx >= 250).mean() * 100), 2)


# [MAU-04] ĐO SÁNG NHƯ MÁY ẢNH: khuôn mặt là chính (độ sáng da giữa mặt, mặt to nặng hơn); không có mặt thì đo toàn
# khung (trung bình cả khung, giữa khung nặng hơn – kiểu Evaluative / Matrix). Mức chuẩn = mức giữa của CHÍNH dự án
# (PHUC 2: mặt L* 66,7, toàn khung 47) -> dự án tông tối / sáng không bị kéo về một mức chung.
LECH_TOI_MAT, LECH_SANG_MAT = 18.0, 13.0     # PHUC 2: mặt < 48,7 (≈5 %, ngược sáng / bóng râm) · > 79,7 (≈3 %, flash gần)
LECH_KHUNG = 20.0                            # ảnh không có mặt: toàn khung lệch mức giữa > 20 L*
MUC_MAT_MD, MUC_KHUNG_MD = 66.7, 47.0        # quét ít ảnh (< 20 ảnh có mặt) thì dùng mức đo ở PHUC 2
EV_MIN, EV_MAX = -1.5, 2.0


def do_sang(bgr, mats):
    """(độ sáng mặt L* hoặc None, độ sáng toàn khung L*, số mặt). mats: [{"box": [x, y, w, h]}] theo toạ độ bgr."""
    L = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32) * (100 / 255)
    H, W = L.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.exp(-(((xx - W / 2) / (0.6 * W)) ** 2 + ((yy - H / 2) / (0.6 * H)) ** 2))
    khung = float((L * g).sum() / g.sum())
    v, w = [], []
    for f in mats or []:
        x, y, bw, bh = [float(t) for t in f["box"][:4]]
        z = L[max(0, int(y + 0.35 * bh)):int(y + 0.8 * bh), max(0, int(x + 0.25 * bw)):int(x + 0.75 * bw)]   # má, mũi
        if z.size >= 4:
            v.append(float(np.median(z)))
            w.append(bw * bh)
    if not v:
        return None, round(khung, 1), 0
    o = np.argsort(v)
    v, w = np.asarray(v)[o], np.asarray(w)[o]
    return round(float(v[np.searchsorted(np.cumsum(w) / w.sum(), 0.5)]), 1), round(khung, 1), len(o)


def ev_can(L_nay, L_muc):
    """Số EV để độ sáng L_nay về L_muc (đo trên độ sáng tuyến tính, như máy ảnh)."""
    Y = lambda L: ((L + 16) / 116) ** 3
    return round(float(np.clip(np.log2(Y(L_muc) / max(Y(L_nay), 1e-4)), EV_MIN, EV_MAX)), 2)


def _xep_loai(ds):
    """Sau khi đo hết: mức chuẩn của dự án -> gắn tối / sáng quá + số EV đề xuất cho từng ảnh."""
    mat = [x["mat"] for x in ds if x["mat"] is not None]
    muc_mat = float(np.median(mat)) if len(mat) >= 20 else MUC_MAT_MD
    muc_k = float(np.median([x["khung"] for x in ds])) if len(ds) >= 20 else MUC_KHUNG_MD
    for x in ds:
        if x["mat"] is not None:
            d, x["ev"] = x["mat"] - muc_mat, ev_can(x["mat"], muc_mat)
            x["toi"], x["sang"] = d < -LECH_TOI_MAT, d > LECH_SANG_MAT
        else:
            d, x["ev"] = x["khung"] - muc_k, ev_can(x["khung"], muc_k)
            x["toi"], x["sang"] = d < -LECH_KHUNG, d > LECH_KHUNG
    return round(muc_mat, 1), round(muc_k, 1)


def trang_thai():
    with _KHOA:
        return dict(TT, ds=list(TT["ds"]))


def bat_dau_quet(viec, doc_nho, dung):
    """viec: [(i, duong, ts)]. doc_nho(duong) -> (BGR nhỏ, các mặt theo toạ độ ảnh nhỏ); dung(img, ts) -> ảnh đã chỉnh
    (không bước mặt). Chạy nền. [MAU-04] đo cả cháy lẫn sáng mặt / toàn khung; xếp loại khi đo xong."""
    with _KHOA:
        if TT["dang"]:
            return {"ok": False, "loi": "Đang quét – chờ xong hoặc bấm Dừng"}
        TT.update(dang=True, dung=False, xong=0, tong=len(viec), ds=[], buoc="Đang quét…", luc=time.time())

    def chay():
        loi, tat_ca = 0, []
        for n, (i, duong, ts) in enumerate(viec):
            if TT["dung"]:
                break
            try:
                nho, mats = doc_nho(duong)
                img = dung(nho, ts)
                c254, c250 = do_chay(img)
                mat, khung, so_mat = do_sang(img, mats)
                tat_ca.append({"i": i, "ten": os.path.basename(duong), "c254": c254, "c250": c250,
                               "chay": c254 >= NGUONG_254 or c250 >= NGUONG_250, "mat": mat, "khung": khung,
                               "so_mat": so_mat, "da_bat": float(ts.get("tran_sang") or 0) > 0,
                               "phoi_sang": float(ts.get("phoi_sang") or 0)})
            except Exception:                              # noqa: BLE001
                loi += 1
            with _KHOA:
                TT["xong"] = n + 1
        muc = _xep_loai(tat_ca) if tat_ca else (MUC_MAT_MD, MUC_KHUNG_MD)
        ds = [x for x in tat_ca if x["chay"] or x["toi"] or x["sang"]]
        ds.sort(key=lambda x: (not x["chay"], -x["c254"], -abs(x["ev"])))      # cháy trước, rồi lệch sáng nhiều
        nc, nt, ns = (sum(x[k] for x in ds) for k in ("chay", "toi", "sang"))
        with _KHOA:
            TT.update(ds=ds, dang=False, muc_mat=muc[0], muc_khung=muc[1],
                      buoc=("Đã dừng" if TT["dung"] else "Xong") + f" – {TT['xong']} ảnh: {nc} cháy, {nt} tối, {ns} sáng quá"
                      f" · mức chuẩn: mặt L* {muc[0]}, toàn khung {muc[1]}" + (f" · {loi} ảnh không đọc được" if loi else ""))

    threading.Thread(target=chay, daemon=True, name="tran_sang_quet").start()
    return {"ok": True, "tong": len(viec)}


def ap_ds(viec, doc_phien, luu_phien):
    """[MAU-04] viec: [(duong, {khoá thanh: giá trị})]. Ghi đúng các thanh đó vào phiên từng ảnh (thông số khác giữ
    nguyên). "phoi_sang_them": cộng thêm vào Phơi sáng đang có (bù sáng theo đo sáng)."""
    so = 0
    for duong, thay in viec:
        ph = doc_phien(duong) or {}
        ts = ph.get("ts")
        if not isinstance(ts, dict) or not thay:
            continue
        thay = dict(thay)
        them = thay.pop("phoi_sang_them", None)
        moi = dict(ts, **{k: float(v) for k, v in thay.items()})
        if them is not None:
            moi["phoi_sang"] = round(min(5.0, max(-5.0, float(ts.get("phoi_sang") or 0) + float(them))), 2)
        luu_phien(duong, moi, ph.get("cs"))
        so += 1
    return {"ok": True, "so": so}
