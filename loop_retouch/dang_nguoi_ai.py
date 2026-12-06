#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dang_nguoi_ai.py – CHỈNH DÁNG TOÀN THÂN kiểu Evoto cho Loop Retouch (chạy hoàn toàn trên máy).

1. Nhận dáng người: Apple Vision (VNDetectHumanBodyPoseRequest) chạy trên vùng cắt quanh TỪNG khuôn mặt
   (ảnh nhóm đông người nhận được nhiều người hơn hẳn so với chạy cả ảnh) -> đầu, cổ, vai, khuỷu, cổ tay, hông,
   gối, cổ chân của từng người; thiếu điểm nào thì ước lượng từ khuôn mặt.
2. Mỗi thanh trượt là một phép uốn mềm quanh đúng bộ phận đó (đầu, cổ, vai, tay, ngực, eo, hông, đùi, bắp chân),
   cộng lại thành một trường dịch chuyển trơn, tính ở lưới nhỏ rồi phóng lên -> một lần remap cho cả ảnh.
3. Mỗi người dùng thông số theo NHÓM của mình (Cô dâu, Chú rể, Nam, Nữ… – hệ nhóm của lõi), nên có thể làm thon eo
   cô dâu mà không đụng chú rể. Chiều cao (kéo chân) là phép kéo dọc chung cho cả ảnh để sàn không bị gãy.
"""
import mac_bo_nho as mbn
import threading
from collections import OrderedDict

import cv2
import numpy as np

try:
    import mat_na_ai as ma
except Exception:  # pragma: no cover
    ma = None

KHOP = {"mui": "head_joint", "co": "neck_1_joint", "vai_a": "left_shoulder_1_joint", "vai_b": "right_shoulder_1_joint",
        "khuyu_a": "left_forearm_joint", "khuyu_b": "right_forearm_joint", "tay_a": "left_hand_joint",
        "tay_b": "right_hand_joint", "hong_a": "left_upLeg_joint", "hong_b": "right_upLeg_joint", "goc": "root",
        "goi_a": "left_leg_joint", "goi_b": "right_leg_joint", "chan_a": "left_foot_joint", "chan_b": "right_foot_joint"}
# thanh trượt (khoá, nhãn, min, max, mặc định)
THANH = [
    ("ai_dang", "AI tạo hình", 0, 100, 0), ("ai_kieu", "Kiểu AI", 0, 4, 0), ("dang_mem", "Dáng người mềm mại", 0, 100, 100),
    ("dau", "Đầu", -100, 100, 0), ("lam_thon", "Làm thon", -100, 100, 0), ("chieu_cao", "Chiều cao", 0, 100, 0),
    ("than_tren", "Chiều dài thân trên", -100, 100, 0),
    ("co_rong_t", "Độ rộng cổ – trái", 0, 100, 0), ("co_rong_p", "Độ rộng cổ – phải", 0, 100, 0),
    ("co_dai", "Chiều dài cổ", -100, 100, 0),
    ("thien_nga_t", "Cổ thiên nga – trái", 0, 100, 0), ("thien_nga_p", "Cổ thiên nga – phải", 0, 100, 0),
    ("vai_t", "Vai – trái", -100, 100, 0), ("vai_p", "Vai – phải", -100, 100, 0),
    ("thon_tay", "Thon cánh tay", -100, 100, 0), ("nang_nguc", "Nâng ngực", -100, 100, 0),
    ("eo_t", "Chiều rộng eo – trái", -100, 100, 0), ("eo_p", "Chiều rộng eo – phải", -100, 100, 0),
    ("hong", "Hông", -100, 100, 0), ("thon_dui", "Thon đùi", -100, 100, 0), ("thon_bap", "Thon bắp chân", -100, 100, 0),
    ("dang_giu_nen", "Bảo vệ nền & người bên cạnh", 0, 100, 0),
]
KHOA = [k for k, *_ in THANH]
# AI tạo hình: mức của từng bộ phận khi thanh AI = 100. Kiểu 0 = tự chọn theo vai / nhóm của người đó.
AI_KIEU = {
    1: ("Nữ – thon gọn", {"lam_thon": 30, "eo_t": 55, "eo_p": 55, "thon_tay": 45, "dau": -12, "co_dai": 30, "thien_nga_t": 35,
                          "thien_nga_p": 35, "vai_t": -15, "vai_p": -15, "nang_nguc": 15, "hong": 12, "thon_dui": 30, "thon_bap": 25}),
    2: ("Nam – vai rộng, gọn", {"lam_thon": 18, "eo_t": 30, "eo_p": 30, "thon_tay": 10, "dau": -8, "co_dai": 10, "vai_t": 35,
                                "vai_p": 35, "hong": -10, "thon_dui": 10}),
    3: ("Trẻ em – nhẹ", {"lam_thon": 10, "eo_t": 10, "eo_p": 10}),
    4: ("Tự nhiên", {"lam_thon": 18, "eo_t": 30, "eo_p": 30, "thon_tay": 22, "dau": -6, "co_dai": 14, "thien_nga_t": 15,
                     "thien_nga_p": 15, "thon_dui": 15, "thon_bap": 10}),
}
_KIEU_NHOM = {"co_dau": 1, "nu": 1, "nu_lon": 1, "chu_re": 2, "nam": 2, "nam_lon": 2, "tre_em": 3}


def kieu_ai(q, f, nhom_cua=None):
    """Kiểu AI tạo hình của một người: chọn tay, hoặc theo vai / nhóm đã gán (Cô dâu, Nữ… -> Nữ), không rõ -> Tự nhiên."""
    k = int(q.get("ai_kieu", 0) or 0)
    if k in AI_KIEU:
        return k
    g = (nhom_cua(q, f) if nhom_cua else "") or ""
    for x in (g, f.get("nhom") or "", f.get("vai") or ""):
        if x in _KIEU_NHOM:
            return _KIEU_NHOM[x]
        if str(x).startswith(("me_", "ba_")):
            return 1
        if str(x).startswith(("bo_", "ong_")):
            return 2
    return 4
LUOI = 640                       # cạnh dài lưới tính trường dịch chuyển
_KHOA = threading.Lock()
_TT = OrderedDict()
_LOI = {}


# ===================== nhận dáng người =====================
@mbn.co_ho
def _vision_dang(bgr):
    import Vision
    from Foundation import NSData
    ok, b = cv2.imencode(".png", bgr)
    h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(b.tobytes(), len(b)), None)
    r = Vision.VNDetectHumanBodyPoseRequest.alloc().initWithCompletionHandler_(None)
    ok, _ = h.performRequests_error_([r], None)
    kq = []
    H, W = bgr.shape[:2]
    for o in (r.results() or []) if ok else []:
        pts, _ = o.recognizedPointsForJointsGroupName_error_(Vision.VNHumanBodyPoseObservationJointsGroupNameAll, None)
        d = {}
        for ten, khoa in KHOP.items():
            p = pts.get(khoa) if pts else None
            if p is not None and p.confidence() > 0.25:
                d[ten] = (float(p.x()) * W, (1 - float(p.y())) * H)
        kq.append(d)
    return kq


def tu_the(anh, mats):
    """Khớp xương từng người (theo thứ tự khuôn mặt), toạ độ 0..1 theo ảnh; None nếu không có Vision."""
    if not mats:
        return []
    k = ((ma.van_tay(anh) if ma else id(anh)), len(mats))
    with _KHOA:
        if k in _TT:
            _TT.move_to_end(k)
            return _TT[k]
    H, W = anh.shape[:2]
    ds = []
    try:
        for f in mats:
            x, y, w, h = f["box"]
            cx, cy = x + w / 2, y + h / 2
            x0, x1 = int(max(0, cx - 3.5 * w)), int(min(W, cx + 3.5 * w))
            y0, y1 = int(max(0, y - 0.8 * h)), int(min(H, y + 10 * h))
            if x1 - x0 < 16 or y1 - y0 < 16:
                ds.append({})
                continue
            o = anh[y0:y1, x0:x1]
            s = min(1.0, 1024 / max(o.shape[:2]))
            nho = cv2.resize(o, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else o
            tot, kc = {}, 1e9
            for d in _vision_dang(nho):
                dau = d.get("mui") or d.get("co")
                if not dau:
                    continue
                px, py = x0 + dau[0] / s, y0 + dau[1] / s
                kk = np.hypot(px - cx, (py - cy) * 0.7)
                if kk < kc and kk < 1.6 * max(w, h):
                    tot, kc = d, kk
            ds.append({t: ((x0 + a / s) / W, (y0 + b / s) / H) for t, (a, b) in tot.items()})
    except Exception as e:
        _LOI["vision"] = str(e)
        return None
    with _KHOA:
        _TT[k] = ds
        while len(_TT) > 20:
            _TT.popitem(last=False)
    return ds


def _khung_nguoi(f, d, W, H):
    """Điểm cơ thể (pixel) của một người; thiếu điểm thì ước lượng từ khuôn mặt. Bên 't' = bên trái ẢNH."""
    x, y, w, h = f["box"]
    hs = max(w, h)
    P = {t: np.array([a * W, b * H], np.float32) for t, (a, b) in (d or {}).items()}
    cx = x + w / 2
    if "co" not in P:
        P["co"] = np.array([cx, y + 1.25 * h], np.float32)
    if "vai_a" not in P or "vai_b" not in P:
        P["vai_a"], P["vai_b"] = np.array([cx - 1.05 * w, y + 1.55 * h], np.float32), np.array([cx + 1.05 * w, y + 1.55 * h], np.float32)
    if "hong_a" not in P or "hong_b" not in P:
        yh = y + 4.0 * h if "goc" not in P else P["goc"][1]
        P["hong_a"], P["hong_b"] = np.array([cx - 0.75 * w, yh], np.float32), np.array([cx + 0.75 * w, yh], np.float32)
    # đổi sang trái / phải theo ẢNH (người quay mặt về máy: tay trái giải phẫu nằm bên phải ảnh)
    lat = P["vai_a"][0] > P["vai_b"][0]
    K = {}
    for g in ("vai", "khuyu", "tay", "hong", "goi", "chan"):
        a, b = P.get(g + "_a"), P.get(g + "_b")
        if lat:
            a, b = b, a
        K[g + "_t"], K[g + "_p"] = a, b
    K["co"], K["mat"], K["hs"] = P["co"], np.array([cx, y + h / 2], np.float32), hs
    K["cam"] = y + h
    K["cx"] = float((K["vai_t"][0] + K["vai_p"][0] + K["hong_t"][0] + K["hong_p"][0]) / 4)
    K["sw"] = float(max(abs(K["vai_p"][0] - K["vai_t"][0]), 1.2 * w))
    K["ys"] = float((K["vai_t"][1] + K["vai_p"][1]) / 2)
    K["yh"] = float(max((K["hong_t"][1] + K["hong_p"][1]) / 2, K["ys"] + 1.2 * h))
    K["yc"] = float(max([v[1] for g in ("chan_t", "chan_p") if (v := K.get(g)) is not None] or [K["yh"] + 4.2 * h]))
    return K


# ===================== trường dịch chuyển =====================
def _bump(d, R):
    """Hàm chuông có giới hạn: 1 ở giữa, về đúng 0 tại |d| = R (không kéo theo người đứng xa)."""
    t = np.clip(1 - (d / R) ** 2, 0, 1)
    return (t * t).astype(np.float32)


def _g(X, Y, c, sx, sy):
    return np.exp(-(((X - c[0]) / sx) ** 2 + ((Y - c[1]) / sy) ** 2)).astype(np.float32)


def _ep_doan(X, Y, a, b, r, k, D):
    """Ép (k>0) / nới (k<0) điểm quanh đoạn a–b về phía trục đoạn (thon tay, đùi, bắp chân)."""
    if a is None or b is None or not k:
        return
    v = b - a
    L2 = float(v @ v) or 1.0
    t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / L2, 0, 1)
    qx, qy = a[0] + t * v[0], a[1] + t * v[1]
    ex, ey = X - qx, Y - qy
    w = np.exp(-(ex * ex + ey * ey) / (r * r)) * np.clip(np.minimum(t, 1 - t) * 6, 0, 1) ** 0.5
    D[0] -= ex * k * w
    D[1] -= ey * k * w


def huong_nguoi(K):
    """1 = đứng thẳng mặt máy; nhỏ dần khi người quay nghiêng (vai hẹp so với đầu) – lúc đó ép ngang eo / hông / thân
    làm méo dáng nhìn nghiêng, nên giảm theo."""
    return float(np.clip((K["sw"] / max(K["hs"], 1.0) - 1.0) / 0.7, 0.45, 1.0))


_NGANG = ("lam_thon", "eo_t", "eo_p", "hong")


def _cong_nguoi(D, X, Y, K, p, m, kieu=4):
    hs, sw, cx, ys, yh, yc = K["hs"], K["sw"], K["cx"], K["ys"], K["yh"], K["yc"]
    a = p.get("ai_dang", 0) / 100                                  # AI tạo hình: cộng bộ thông số của kiểu đã chọn
    ai = AI_KIEU.get(kieu, AI_KIEU[4])[1]
    hn = huong_nguoi(K) if p.get("dang_giu_nen", 0) else 1.0      # chế độ tinh tế: theo hướng đứng của người
    v = lambda k, _=0.0: max(-1.5, min(1.5, (p.get(k, 0) + a * ai.get(k, 0)) / 100 * (hn if k in _NGANG else 1.0)))
    # đầu: phóng / thu quanh tâm mặt
    k = v("dau")
    if k:
        G = _g(X, Y, K["mat"], 0.95 * hs * m, 1.05 * hs * m)
        D[0] += (X - K["mat"][0]) * 0.22 * k * G
        D[1] += (Y - K["mat"][1]) * 0.22 * k * G
    # làm thon cả người: ép ngang về trục thân
    k = v("lam_thon")
    if k:
        wy = np.clip((Y - (ys - 0.4 * hs)) / (0.6 * hs), 0, 1) * np.clip(((yc + 0.3 * hs) - Y) / (0.6 * hs), 0, 1)
        wx = _bump(X - cx, 1.5 * sw * m)
        D[0] -= (X - cx) * 0.15 * k * wx * wy
    # chiều dài thân trên: kéo dọc vùng vai -> hông, phần dưới dịch theo rồi êm dần
    k = v("than_tren")
    if k:
        d = 0.16 * k * (np.clip(Y, ys, yh) - ys)
        d = np.where(Y > yh, d * np.clip(1 - (Y - yh) / (2.5 * hs * m), 0, 1), d)
        D[1] += d * _bump(X - cx, 1.6 * sw * m)
    # cổ: độ rộng (trái / phải), chiều dài, cổ thiên nga
    tam_co = np.array([K["co"][0], (K["cam"] + ys) / 2], np.float32)
    for k_ten, ben in (("co_rong_t", -1), ("co_rong_p", 1)):
        k = v(k_ten)
        if k:
            G = _g(X, Y, tam_co, 0.5 * hs * m, 0.35 * hs * m) * (np.sign(X - tam_co[0]) == ben)
            D[0] -= (X - tam_co[0]) * 0.36 * k * G
    k = v("co_dai")
    if k:
        tren = K["mat"][1] - 1.6 * hs
        wy = np.clip((ys - Y) / max(ys - K["cam"], 1), 0, 1) * np.clip((Y - tren) / (0.8 * hs), 0, 1)
        D[1] -= 0.20 * hs * k * wy * np.exp(-((X - K["co"][0]) / (1.1 * hs * m)) ** 2)
    for k_ten, s_ten in (("thien_nga_t", "vai_t"), ("thien_nga_p", "vai_p")):
        k = v(k_ten)
        S = K.get(s_ten)
        if k and S is not None:
            M = np.array([(K["co"][0] + S[0]) / 2, S[1] - 0.18 * hs], np.float32)
            D[1] += 0.14 * hs * k * _g(X, Y, M, 0.32 * hs * m, 0.28 * hs * m)
    # vai: rộng ra / hẹp lại từng bên
    for k_ten, s_ten, ben in (("vai_t", "vai_t", -1), ("vai_p", "vai_p", 1)):
        k = v(k_ten)
        S = K.get(s_ten)
        if k and S is not None:
            D[0] += ben * 0.18 * hs * k * _g(X, Y, S, 0.5 * hs * m, 0.6 * hs * m)
    # tay
    k = v("thon_tay") * 0.38
    for b in ("t", "p"):
        _ep_doan(X, Y, K.get("vai_" + b), K.get("khuyu_" + b), 0.38 * hs * m, k, D)
        _ep_doan(X, Y, K.get("khuyu_" + b), K.get("tay_" + b), 0.30 * hs * m, k, D)
    # ngực
    k = v("nang_nguc")
    if k:
        c = np.array([cx, ys + 0.35 * (yh - ys)], np.float32)
        D[1] -= 0.10 * (yh - ys) * k * _g(X, Y, c, 0.5 * sw * m, 0.2 * (yh - ys) * m)
    # eo (trái / phải): ép ngang ở tầm eo
    ye = ys + 0.68 * (yh - ys)
    gy = np.exp(-((Y - ye) / (0.22 * (yh - ys) * m)) ** 2)
    for k_ten, ben in (("eo_t", -1), ("eo_p", 1)):
        k = v(k_ten)
        if k:
            D[0] -= (X - cx) * 0.30 * k * gy * _bump(X - cx, 1.15 * sw * m) * (np.sign(X - cx) == ben)
    # hông
    k = v("hong")
    if k:
        D[0] += (X - cx) * 0.18 * k * np.exp(-((Y - yh) / (0.3 * (yh - ys) * m)) ** 2) * _bump(X - cx, 1.3 * sw * m)
    # chân
    k = v("thon_dui") * 0.35
    for b in ("t", "p"):
        _ep_doan(X, Y, K.get("hong_" + b), K.get("goi_" + b), 0.5 * hs * m, k, D)
    k = v("thon_bap") * 0.35
    for b in ("t", "p"):
        _ep_doan(X, Y, K.get("goi_" + b), K.get("chan_" + b), 0.32 * hs * m, k, D)


def can_chinh(p):
    return any(p.get(k, 0) for k in KHOA if k not in ("dang_mem", "ai_kieu", "dang_giu_nen"))


def _bao_ve(D, gw, gh, s, ks, giu, anh, phan_nguoi, chu):
    """Chế độ tinh tế (giu 0..1): trường dịch của từng người chỉ tác động lên chính người đó + nền sát quanh,
    không kéo người đứng cạnh; nền xa người và đường thẳng của nền (cột, khung cửa, gạch sàn) giữ thẳng."""
    try:
        kq = phan_nguoi(gw, gh) if phan_nguoi else None
    except Exception as e:
        _LOI["bao_ve"] = str(e)
        kq = None
    if kq is None:
        return D
    nhom, nhan = kq
    hs = float(np.median([K["hs"] for K in ks])) * s if ks else gw * 0.05
    kc = cv2.distanceTransform((nhom < 0.5).astype(np.uint8), cv2.DIST_L2, 5)     # khoảng cách tới người gần nhất
    nen = np.clip((kc - 0.05 * hs) / (0.35 * hs), 0, 1)
    nen = (nen * nen * (3 - 2 * nen)).astype(np.float32)
    g = cv2.cvtColor(cv2.resize(anh, (gw, gh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    jxx, jyy, jxy = [cv2.GaussianBlur(v, (0, 0), 2.0) for v in (gx * gx, gy * gy, gx * gy)]
    ket = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / (jxx + jyy + 1e-3)      # độ "thẳng" của cấu trúc (0..1)
    duong = np.clip(ket * np.sqrt(jxx + jyy) / 40, 0, 1)
    duong = cv2.dilate(duong, np.ones((3, 3), np.uint8))
    w = 1 - giu * nen * (0.85 + 0.15 * duong)
    return D * w[None]


def ap_dang(out, mats, p, tham_so_nguoi, anh_goc=None, nhom_cua=None, phan_nguoi=None):
    """Uốn dáng mọi người trong ảnh. tham_so_nguoi(p, f) -> thông số theo nhóm của người đó."""
    ds_p = [tham_so_nguoi(p, f) for f in mats]
    co_cuc_bo = any(can_chinh(dict(q, chieu_cao=0)) for q in ds_p)
    cao = p.get("chieu_cao", 0) + p.get("ai_dang", 0) * 0.3
    if not co_cuc_bo and not cao:
        return out
    H, W = out.shape[:2]
    anh = anh_goc if anh_goc is not None and anh_goc.shape[:2] == (H, W) else out
    tt = tu_the(anh, mats) or [{} for _ in mats]
    s = min(1.0, LUOI / max(H, W))
    gw, gh = max(8, int(round(W * s))), max(8, int(round(H * s)))
    sx, sy = gw / W, gh / H
    # toạ độ ảnh của tâm từng ô lưới – khớp đúng cách cv2.resize phóng lưới lên (không lệch nửa ô = cả ảnh dịch ~1.5 px)
    X, Y = np.meshgrid((np.arange(gw, dtype=np.float32) + 0.5) / sx - 0.5, (np.arange(gh, dtype=np.float32) + 0.5) / sy - 0.5)
    lx = lambda a: (a + 0.5) * sx - 0.5                          # toạ độ ảnh -> chỉ số lưới
    ly = lambda a: (a + 0.5) * sy - 0.5
    D = np.zeros((2, gh, gw), np.float32)
    ks = []
    giu = float(p.get("dang_giu_nen", 0) or 0) / 100
    nhan = None
    if giu > 0 and phan_nguoi is not None:
        try:
            kq = phan_nguoi(gw, gh)
            nhan = kq[1] if kq is not None else None
        except Exception as e:
            _LOI["bao_ve"] = str(e)
    for i, (f, d, q) in enumerate(zip(mats, tt, ds_p)):
        K = _khung_nguoi(f, d, W, H)
        ks.append(K)
        if can_chinh(dict(q, chieu_cao=0)):
            q = dict(q, dang_giu_nen=p.get("dang_giu_nen", 0))
            if nhan is None:
                _cong_nguoi(D, X, Y, K, q, 0.6 + 0.6 * q.get("dang_mem", 100) / 100, kieu_ai(q, f, nhom_cua))
                continue
            Di = np.zeros_like(D)
            _cong_nguoi(Di, X, Y, K, q, 0.6 + 0.6 * q.get("dang_mem", 100) / 100, kieu_ai(q, f, nhom_cua))
            khac = ((nhan >= 0) & (nhan != i)).astype(np.float32)          # người khác: không bị kéo theo
            khac = cv2.GaussianBlur(khac, (0, 0), max(1.0, 0.08 * K["hs"] * s))
            D += Di * (1 - giu * np.clip(khac * 1.6, 0, 1))[None]
    if giu > 0:
        D = _bao_ve(D, gw, gh, s, ks, giu, anh, phan_nguoi, None)
    # bản đồ ngược: điểm đích lấy màu từ (điểm - dịch chuyển), một bước lặp để chính xác hơn khi uốn mạnh
    Mx, My = X - D[0], Y - D[1]
    Mx = X - cv2.remap(D[0], lx(Mx), ly(My), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    My = Y - cv2.remap(D[1], lx(X - D[0]), ly(Y - D[1]), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if cao:                                                       # kéo dài chân: kéo dọc chung dưới tầm hông
        y_hong = float(np.median([K["yh"] for K in ks])) if ks else H * 0.55
        ys = np.arange(H, dtype=np.float32)
        hs = float(np.median([K["hs"] for K in ks])) if ks else H * 0.05
        kk = 1 + cao / 100 * 0.14 * np.clip((ys - y_hong) / (1.5 * hs), 0, 1)
        di = np.cumsum(kk) - kk[0]
        nguon = np.interp(ys, di, ys).astype(np.float32)          # hàng đích -> hàng nguồn
        hang = np.interp(Y[:, 0], ys, nguon).astype(np.float32)   # trên lưới
        Mx = cv2.remap(Mx, lx(X), np.repeat(ly(hang)[:, None], gw, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        My = cv2.remap(My, lx(X), np.repeat(ly(hang)[:, None], gw, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    mx = cv2.resize(Mx, (W, H), interpolation=cv2.INTER_LINEAR)
    my = cv2.resize(My, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.remap(out, mx, my, cv2.INTER_LANCZOS4 if max(H, W) <= 2400 else cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REFLECT)
