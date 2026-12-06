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
MAC_DINH = {k: md for k, _, _, _, md in THANH}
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


def ap(bgr, p):
    """bgr uint8. p: thông số (tran_sang 0..100, tran_nguong L*). Trả ảnh mới hoặc chính bgr."""
    s = float(p.get("tran_sang", 0) or 0) / 100
    if s <= 0 or bgr is None or bgr.ndim != 3:
        return bgr
    tran = float(p.get("tran_nguong", MAC_DINH["tran_nguong"]) or MAC_DINH["tran_nguong"])
    tran = min(100.0, max(60.0, tran))
    goi = tran - GOI
    H, W = bgr.shape[:2]
    # 1. tìm nhanh trên ảnh nhỏ: không có nền nào vượt gối thì thôi
    r = max(1, int(round(max(H, W) / 700)))
    nho = cv2.resize(bgr, (max(8, W // r), max(8, H // r)), interpolation=cv2.INTER_AREA) if r > 1 else bgr
    Ln = cv2.cvtColor(nho.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)[..., 0]
    rad = max(2, int(max(Ln.shape) / 90))                     # ~1 % cạnh dài: nền đủ to để giữ chi tiết (vân, tóc)
    bn = cv2.ximgproc.guidedFilter(Ln, Ln, rad, 4.0)          # lọc giữ cạnh: áo trắng cạnh vest đen không loang
    if float(bn.max()) <= goi:
        return bgr
    dn = (_uon(bn, goi, tran) - bn) * s                       # phần hạ của nền (<= 0), trên ảnh nhỏ
    # 2. đưa phần hạ về cỡ thật, bám cạnh theo độ sáng ảnh thật (không viền)
    lab = cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L = lab[..., 0]
    d = cv2.resize(dn, (W, H), interpolation=cv2.INTER_LINEAR) if r > 1 else dn
    if r > 1:
        d = cv2.ximgproc.guidedFilter(L, d.astype(np.float32), max(2, rad * r // 2), 4.0)
    d = np.minimum(d, 0)
    if float(d.min()) > -0.05:
        return bgr
    lab[..., 0] = np.clip(L + d, 0, 100)
    out = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    out = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
    m = d < -0.05                                              # ngoài vùng hạ: giữ đúng từng điểm ảnh cũ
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


def trang_thai():
    with _KHOA:
        return dict(TT, ds=list(TT["ds"]))


def bat_dau_quet(viec, doc_nho, dung):
    """viec: [(i, duong, ts)]. doc_nho(duong) -> BGR nhỏ; dung(img, ts) -> ảnh đã chỉnh (không mặt). Chạy nền."""
    with _KHOA:
        if TT["dang"]:
            return {"ok": False, "loi": "Đang quét – chờ xong hoặc bấm Dừng"}
        TT.update(dang=True, dung=False, xong=0, tong=len(viec), ds=[], buoc="Đang quét…", luc=time.time())

    def chay():
        loi = 0
        for n, (i, duong, ts) in enumerate(viec):
            if TT["dung"]:
                break
            try:
                c254, c250 = do_chay(dung(doc_nho(duong), ts))
                if c254 >= NGUONG_254 or c250 >= NGUONG_250:
                    with _KHOA:
                        TT["ds"].append({"i": i, "ten": os.path.basename(duong), "c254": c254, "c250": c250,
                                         "da_bat": float(ts.get("tran_sang") or 0) > 0})
            except Exception:                              # noqa: BLE001
                loi += 1
            with _KHOA:
                TT["xong"] = n + 1
        with _KHOA:
            TT["ds"].sort(key=lambda x: (-x["c254"], -x["c250"]))
            TT.update(dang=False, buoc=("Đã dừng" if TT["dung"] else "Xong") +
                      f" – {len(TT['ds'])}/{TT['xong']} ảnh cháy" + (f", {loi} ảnh không đọc được" if loi else ""))

    threading.Thread(target=chay, daemon=True, name="tran_sang_quet").start()
    return {"ok": True, "tong": len(viec)}


def ap_ds(viec, muc, nguong, doc_phien, luu_phien):
    """viec: [duong]. Ghi tran_sang / tran_nguong vào phiên từng ảnh (các thông số khác giữ nguyên)."""
    so = 0
    for duong in viec:
        ph = doc_phien(duong) or {}
        ts = ph.get("ts")
        if not isinstance(ts, dict):
            continue
        ts = dict(ts, tran_sang=float(muc), tran_nguong=float(nguong))
        luu_phien(duong, ts, ph.get("cs"))
        so += 1
    return {"ok": True, "so": so}
