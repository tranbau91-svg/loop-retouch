#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hoc_da_anh.py – HỌC DA THEO ẢNH EVOTO: với từng ảnh, dò các thanh DA của Loop Retouch sao cho vùng da trên mặt
giống ảnh Evoto nhất (độ mịn ở 3 cỡ chi tiết + màu da L*a*b*). Không đọc thanh trượt Evoto (thang hai bên không
tương ứng – đổi qua lại sai lệch nhiều).

Cách làm (nhanh: chỉ dựng lại vùng quanh mặt):
  1. đặt ảnh RAW lên đúng khung ảnh Evoto (SIFT + RANSAC), dựng màu đã học trên CẢ ảnh (màu phụ thuộc toàn ảnh);
  2. cắt vùng quanh các mặt đủ lớn, tìm mặt + mặt nạ da (bỏ mắt, mày, môi);
  3. đo ảnh Evoto trên mặt nạ da: tỉ lệ chi tiết rất nhỏ / nhỏ / vừa so với RAW và màu da trung vị;
  4. dò lần lượt (vài vòng) từng thanh: da_evoto, van_da, xoa_mun, da_mem, sang_da, hong_da, da_am trên vùng cắt
     đã có màu -> chọn giá trị làm sai khác nhỏ nhất. Không dùng "Mịn da" (≥ 15 phủ lớp xám có viền trên mặt lớn).
Trả về {thanh: giá trị} + báo cáo (sai khác trước / sau).
"""
import cv2
import numpy as np

OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176,
        149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
BO = [[33, 160, 158, 133, 153, 144], [362, 385, 387, 263, 373, 380],
      [61, 185, 40, 39, 37, 0, 267, 269, 270, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146],
      [70, 63, 105, 66, 107, 55, 65, 52, 53, 46], [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]]

# (thanh, các giá trị thử) – thứ tự dò
LUOI = [("da_evoto", [0, 20, 35, 50, 65, 80, 90]), ("van_da", [15, 30, 45, 60, 75]), ("xoa_mun", [0, 50, 100]),
        ("da_mem", [0, 15, 30, 45, 60]), ("sang_da", [-20, 0, 15, 30, 45, 60, 80]), ("hong_da", [-30, -15, 0, 15, 30]),
        ("da_am", [-30, -15, 0, 15, 30]), ("do_net_da", [0, 15, 30])]
MAC_DINH = {"da_evoto": 0, "van_da": 55, "xoa_mun": 0, "da_mem": 0, "sang_da": 0, "hong_da": 0, "da_am": 0, "do_net_da": 0}
MAT_TOI_THIEU = 110                     # mặt nhỏ hơn (px trên khung Evoto) thì không đo da được


def mat_na_da(lm, shape):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [lm[OVAL].astype(np.int32)], 255)
    for poly in BO:
        cv2.fillPoly(m, [cv2.convexHull(lm[poly].astype(np.int32))], 0)
    w = float(np.linalg.norm(lm[234] - lm[454]))
    k = max(3, int(w * .05))
    return cv2.erode(m, np.ones((k, k), np.uint8)) > 0, w


def _L(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)


def _lab(img, m):
    x = cv2.cvtColor(img[..., ::-1].astype(np.float32) / 255, cv2.COLOR_RGB2LAB)[m]
    return np.median(x, 0)


def _nang(L, m, s):
    hp = L - cv2.GaussianBlur(L, (0, 0), s)
    e = cv2.GaussianBlur(hp * hp, (0, 0), 4 * s)
    return float(np.median(np.sqrt(e[m]))) + 1e-3


def _khop_L(L, Lref, m):
    qs = np.linspace(2, 98, 40)
    return np.interp(L, np.percentile(L[m], qs), np.percentile(Lref[m], qs))


class Do:
    """Số đo của một vùng mặt: chi tiết 3 cỡ (sau khi khớp tông L với Evoto để chỉ so chi tiết) + màu da."""

    def __init__(self, raw, evoto, m, w):
        self.m, self.tl = m, [w / 500, w / 150, w / 50]
        self.Le = _L(evoto)
        self.b0 = [_nang(_khop_L(_L(raw), self.Le, m), m, s) for s in self.tl]
        self.ev_ct = [_nang(self.Le, m, s) / b for s, b in zip(self.tl, self.b0)]
        self.ev_lab = _lab(evoto, m)

    def sai(self, out):
        ct = [_nang(_khop_L(_L(out), self.Le, self.m), self.m, s) / b for s, b in zip(self.tl, self.b0)]
        # chi tiết vừa trọng số thấp: chữ watermark mờ của Evoto làm số đo ở cỡ này cao giả
        d_ct = sum(w_ * abs(np.log(a / b)) for w_, a, b in zip((1.0, 1.0, 0.4), ct, self.ev_ct))
        lab = _lab(out, self.m)
        d_mau = float(np.linalg.norm((lab - self.ev_lab) * [1.0, 1.3, 1.3]))
        return d_ct * 6 + d_mau, ct, lab


def khop(goc, evoto, ts_mau, ca, chinh, tim_mats, ghi=lambda *a: None):
    """goc: RAW (BGR), evoto: khung Evoto đã cắt (sRGB), ts_mau: thông số màu đã học (dạng phiên chỉnh).
    chinh(img, mats, p) -> ảnh; tim_mats(img) -> mats đầy đủ (mặt, vai, phân vùng).
    Trả về (thông số da {thanh: giá trị} hoặc {}, báo cáo)."""
    import video_mau as vm
    a = vm.can_khop(goc, evoto)
    if a is None:
        return {}, {"loi": "không căn được RAW với khung Evoto"}
    g, k, hop = a
    s = min(1.0, 2000 / max(g.shape[:2]))
    if s < 1:
        g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        k = cv2.resize(k, (g.shape[1], g.shape[0]), interpolation=cv2.INTER_AREA)
        hop = cv2.resize(hop.astype(np.uint8), (g.shape[1], g.shape[0])) > 0
    mats = tim_mats(g)
    mats_lm = [f for f in mats if f.get("lm") is not None and f["box"][2] >= MAT_TOI_THIEU]
    if not mats_lm:
        return {}, {"bo_qua": "không có mặt đủ lớn để học da"}
    base = chinh(g.copy(), [dict(f) for f in mats], ca.doc_tham_so(ts_mau))       # màu đã học trên cả ảnh
    # vùng cắt quanh các mặt đủ lớn
    xs = [f["box"][0] for f in mats_lm] + [f["box"][0] + f["box"][2] for f in mats_lm]
    ys = [f["box"][1] for f in mats_lm] + [f["box"][1] + f["box"][3] for f in mats_lm]
    pad = 0.5 * max(f["box"][2] for f in mats_lm)
    x0, y0 = int(max(0, min(xs) - pad)), int(max(0, min(ys) - pad))
    x1, y1 = int(min(g.shape[1], max(xs) + pad)), int(min(g.shape[0], max(ys) + pad))
    gc, kc, bc_ = g[y0:y1, x0:x1], k[y0:y1, x0:x1], base[y0:y1, x0:x1]
    sc = min(1.0, 260 / max(f["box"][2] for f in mats_lm))   # mặt lớn nhất ~260 px: đủ đo, dựng nhanh
    if sc < 1:
        gc, kc, bc_ = (cv2.resize(x, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA) for x in (gc, kc, bc_))
    hop_c = cv2.resize(hop[y0:y1, x0:x1].astype(np.uint8), (gc.shape[1], gc.shape[0])) > 0
    mats_c = tim_mats(gc)
    # mặt nạ da gộp các mặt (mỗi mặt đo riêng rồi cộng sai khác)
    dos = []
    for f in mats_c:
        if f.get("lm") is None or f["box"][2] < MAT_TOI_THIEU * sc:
            continue
        m, w = mat_na_da(np.asarray(f["lm"], np.float32)[:, :2], gc.shape)
        m &= hop_c
        if m.sum() > 400:
            dos.append(Do(gc, kc, m, w))
    if not dos:
        return {}, {"bo_qua": "không đo được vùng da"}
    nen = ca.doc_tham_so({})                       # chỉ thanh da, chồng lên ảnh đã có màu

    def thu(p):
        q = dict(nen)
        q.update(p)
        out = chinh(bc_.copy(), [dict(f) for f in mats_c], q)
        return sum(d.sai(out)[0] for d in dos), out
    p = dict(MAC_DINH)
    sai0, _ = thu(p)
    tot = sai0
    for vong in range(2):
        for ten, ds in LUOI:
            for v in ds:
                if v == p[ten]:
                    continue
                q = dict(p, **{ten: v})
                e, _ = thu(q)
                if e < tot - 1e-6:
                    tot, p = e, q
        ghi(f"vòng {vong + 1}: sai {sai0:.2f} -> {tot:.2f}")
    out = thu(p)[1]
    bc = {"sai_truoc": round(sai0, 2), "sai_sau": round(tot, 2), "so_mat": len(dos),
          "evoto_chi_tiet": [round(x, 2) for x in dos[0].ev_ct],
          "loop_chi_tiet": [round(x, 2) for x in dos[0].sai(out)[1]]}
    return {k_: float(v) for k_, v in p.items()}, bc


# ================= BẢN ĐỒ CHỈNH SỬA THẤP TẦN (sáng tối & vùng chuyển theo ảnh Evoto) =================
# Evoto làm sáng mặt và LAN MƯỢT xuống cổ, ra tai, chân tóc, quanh mũi, quanh mắt (dodge & burn mềm) – thanh trượt
# theo mặt nạ của Loop không bắt chước được (ranh giới mặt nạ cố định). Học thẳng phần chênh lệch L*a*b* thấp tần
# giữa ảnh Evoto và ảnh Loop (sau màu + da) trên TỪNG ẢNH, làm mượt bám cạnh (không loang qua tóc / nền, bỏ chữ
# watermark & chi tiết nhỏ), lưu bản đồ nhỏ (cạnh dài 384) theo toạ độ ảnh RAW; lúc dựng cộng vào trước bước tạo hình.
CANH_BD = 384


def _H_goc_sang_vung(goc, vung):
    import video_mau as vm
    k1, d1, _ = vm._diem(goc, 1600, 4000)
    k2, d2, _ = vm._diem(vung, 1600, 4000)
    if d1 is None or d2 is None:
        return None
    tot = [a for a, b in cv2.BFMatcher().knnMatch(d1, d2, k=2) if a.distance < 0.75 * b.distance]
    if len(tot) < 40:
        return None
    H, _ = cv2.findHomography(k1[[a.queryIdx for a in tot]], k2[[a.trainIdx for a in tot]], cv2.RANSAC, 3.0)
    return H


def hoc_ban_do(goc, vung, ts, ca, chinh, tim_mats):
    """-> (bản đồ float16 h×w×4 [dL, da, db, trọng số] theo toạ độ goc, báo cáo) hoặc (None, lý do)."""
    s = min(1.0, 1600 / max(goc.shape[:2]))
    g = cv2.resize(goc, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else goc
    H = _H_goc_sang_vung(g, vung)
    if H is None:
        return None, {"loi": "không căn được khung Evoto"}
    h, w = g.shape[:2]
    ev = cv2.warpPerspective(vung, np.linalg.inv(H), (w, h), flags=cv2.INTER_AREA)
    hop = cv2.warpPerspective(np.full(vung.shape[:2], 255, np.uint8), np.linalg.inv(H), (w, h)) > 0
    out = chinh(g.copy(), [dict(f) for f in tim_mats(g)], ca.doc_tham_so(ts))
    sb = CANH_BD / max(h, w)
    nho = lambda x: cv2.resize(x, (max(1, round(w * sb)), max(1, round(h * sb))), interpolation=cv2.INTER_AREA)
    lab = lambda x: cv2.cvtColor(nho(x)[..., ::-1].astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    Le, Lo = lab(ev), lab(out)
    wv = nho(cv2.erode(hop.astype(np.uint8) * 255, np.ones((15, 15), np.uint8)).astype(np.float32) / 255)
    d = (Le - Lo) * wv[..., None]
    guide = Lo[..., 0] / 100
    r, eps = max(4, int(CANH_BD / 48)), 0.004
    gf = lambda x: cv2.ximgproc.guidedFilter(guide.astype(np.float32), x.astype(np.float32), r, eps)
    wm = np.maximum(gf(wv), 1e-3)
    bd = np.stack([gf(d[..., c]) / wm for c in range(3)], -1)
    bd = cv2.GaussianBlur(bd, (0, 0), 1.2)                     # bỏ nốt răng cưa / chữ watermark còn sót
    bd[..., 0] = np.clip(bd[..., 0], -18, 18)
    bd[..., 1:] = np.clip(bd[..., 1:], -8, 8)
    tw = np.clip(cv2.GaussianBlur(wv, (0, 0), 3), 0, 1)
    tin = (wv > 0.6).astype(np.float32)                        # mép ngoài khung Evoto (Evoto cắt vài %): kéo dài giá trị
    mo = cv2.GaussianBlur(tin, (0, 0), 10)                     # gần nhất, xa hẳn thì mờ về 0 (khỏi thành viền khác màu)
    keo = cv2.GaussianBlur(bd * tin[..., None], (0, 0), 10) / np.maximum(mo, 1e-3)[..., None]
    keo *= np.clip(mo * 20, 0, 1)[..., None]
    bd = bd * tin[..., None] + keo * (1 - tin[..., None])
    kq = np.dstack([bd, tw]).astype(np.float16)
    return kq, {"dL_tb": round(float(np.abs(bd[..., 0]).mean()), 2), "dL_max": round(float(np.abs(bd[..., 0]).max()), 1)}


_BD = {}


def doc_ban_do(duong):
    try:
        t = __import__("os").path.getmtime(duong)
    except OSError:
        return None
    if _BD.get(duong, (None,))[0] != t:
        _BD[duong] = (t, np.load(duong).astype(np.float32))
        while len(_BD) > 8:
            _BD.pop(next(iter(_BD)))
    return _BD[duong][1]


def ap_ban_do(out, bd, muc, ti_le=1.0):
    """Cộng bản đồ chỉnh sửa (thang L*a*b*) vào ảnh BGR uint8, mức 0..1.
    ti_le != 1: bản đồ học ở khung khác (khung cắt sửa méo của macOS = khung không sửa phóng ti_le quanh tâm) ->
    điểm ảnh x của khung đang dùng lấy bản đồ tại ti_le·(x − tâm) + tâm (mép ngoài vùng học: kéo dài mép)."""
    if bd is None or muc <= 0:
        return out
    H, W = out.shape[:2]
    m = cv2.resize(bd[..., :3], (W, H), interpolation=cv2.INTER_CUBIC)
    if abs(ti_le - 1) > 1e-4:
        cx, cy = (W - 1) / 2, (H - 1) / 2
        M = np.float32([[ti_le, 0, (1 - ti_le) * cx], [0, ti_le, (1 - ti_le) * cy]])
        m = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    lab = cv2.cvtColor(out[..., ::-1].astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    lab += m * muc
    rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
    return (np.clip(rgb, 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8)
