#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bo_cuc.py – TỰ ĐỘNG BỐ CỤC / CẮT ẢNH BẰNG AI cho Loop Retouch (chạy hoàn toàn trên máy).

Dữ liệu AI dùng để quyết định khung cắt:
  - khuôn mặt + vai trò (cô dâu, chú rể…) của lõi;
  - khớp xương từng người (Apple Vision body pose – dang_nguoi_ai): đầu, vai, hông, gối, cổ chân;
  - vùng người chính xác + nhãn từng người (Apple Vision – mat_na_ai);
  - bản đồ "điểm thu hút ánh nhìn" (Apple Vision attention saliency): phần ảnh người xem nhìn vào đầu tiên.
Nguyên tắc bố cục (chọn được, hoặc Tự động):
  - 1/3     : mắt chủ thể nằm trên đường 1/3 trên, chủ thể ở cột 1/3 trái hoặc phải, chừa khoảng trống phía
              người đó đang hướng mặt (lead room);
  - Chính giữa: chủ thể ở giữa khung (ảnh nhóm, ảnh đối xứng), mắt ở khoảng 1/3 trên (đủ khoảng trống trên đầu);
  - Xoắn ốc vàng: chủ thể ở điểm tỉ lệ vàng (0,382 / 0,618) – tâm xoắn ốc;
  - Tự động : nhóm ≥ 3 người hoặc chủ thể rộng -> Chính giữa; 1–2 người -> 1/3.
Kiểu khung người: Toàn thân / Ba phần tư (giữa đùi) / Nửa người (ngang eo) / Chân dung (ngực trở lên) / Tự động
(lấy kiểu rộng nhất mà ảnh còn chứa được).
Mỗi khung thử được chấm điểm: đặt đúng điểm bố cục, không cắt mặt / đầu, không cắt ngang khớp (gối, cổ chân, khuỷu,
cổ tay), đủ khoảng trống trên đầu, giữ phần ảnh thu hút ánh nhìn, không cắt ngang mặt người đứng ở rìa, cỡ chủ thể
vừa khung. Khung điểm tốt nhất được chọn.
"""
import mac_bo_nho as mbn
import cv2
import numpy as np

QUY_TAC = ["Tự động", "1/3", "Chính giữa", "Xoắn ốc vàng"]
KHUNG = ["Tự động", "Toàn thân", "Ba phần tư (giữa đùi)", "Nửa người (ngang eo)", "Chân dung (ngực trở lên)"]
CHU_THE = ["Tất cả mọi người", "Cô dâu & chú rể", "Người nổi bật nhất"]
_DOI = {"co_dau", "chu_re", "cap_doi"}


@mbn.co_ho
def saliency(bgr):
    """Bản đồ thu hút ánh nhìn 0..1 (cỡ ảnh) của Apple Vision; None nếu không có."""
    try:
        import Quartz
        import Vision
        from Foundation import NSData
        ok, b = cv2.imencode(".jpg", bgr)
        h = Vision.VNImageRequestHandler.alloc().initWithData_options_(NSData.dataWithBytes_length_(b.tobytes(), len(b)), None)
        r = Vision.VNGenerateAttentionBasedSaliencyImageRequest.alloc().initWithCompletionHandler_(None)
        ok, _ = h.performRequests_error_([r], None)
        if not ok or not r.results():
            return None
        pb = r.results()[0].pixelBuffer()
        Quartz.CVPixelBufferLockBaseAddress(pb, 1)
        try:
            w, hh = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb)
            bpr = Quartz.CVPixelBufferGetBytesPerRow(pb)
            a = np.frombuffer(Quartz.CVPixelBufferGetBaseAddress(pb).as_buffer(bpr * hh), np.float32).reshape(hh, bpr // 4)[:, :w].copy()
        finally:
            Quartz.CVPixelBufferUnlockBaseAddress(pb, 1)
        a = np.clip(a, 0, None)
        return cv2.resize(a / max(float(a.max()), 1e-6), (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR)
    except Exception:
        return None


def _nguoi(f, K, khung):
    """Hộp cần giữ của một người theo kiểu khung + mắt + các khớp không nên cắt ngang."""
    x, y, w, h = f["box"]
    top = y - 0.45 * h
    mat = y + 0.42 * h
    ys, yh = K["ys"], K["yh"]
    goi = [v[1] for v in (K.get("goi_t"), K.get("goi_p")) if v is not None]
    chan = [v[1] for v in (K.get("chan_t"), K.get("chan_p")) if v is not None]
    day = {1: (max(chan) + 0.35 * h) if chan else K["yc"] + 0.3 * h,
           2: yh + 0.55 * ((max(goi) if goi else yh + 2.0 * h) - yh),
           3: ys + 0.78 * (yh - ys),
           4: ys + 0.9 * h}[khung]
    xs = [K["cx"] - 0.55 * K["sw"], K["cx"] + 0.55 * K["sw"], x - 0.35 * w, x + w * 1.35]
    for g in ("vai", "khuyu", "tay", "hong", "goi", "chan"):
        for b in ("t", "p"):
            v = K.get(f"{g}_{b}")
            if v is not None and v[1] <= day:
                xs.append(v[0] + (0.3 * h if b == "p" else -0.3 * h))
    khop = [v[1] for g in ("goi", "chan", "khuyu", "tay") for b in ("t", "p") if (v := K.get(f"{g}_{b}")) is not None]
    khop += [yh]
    # hướng mặt: mũi lệch khỏi tâm mặt -> người đang nhìn sang phía đó
    huong = 0.0
    lm = f.get("lm")
    if lm is not None and len(lm) > 4:
        huong = float(np.clip((lm[4][0] - (x + w / 2)) / (0.25 * w), -1, 1))
    return {"hop": [min(xs), top, max(xs), day], "mat": mat, "cx": x + w / 2, "khop": khop, "huong": huong,
            "dien_tich": w * h}


def tinh(img, mats, tu_the, khung_nguoi, ti_le=0.0, quy_tac=0, khung=0, chu_the=0, nhan=None):
    """img BGR (cỡ xem trước), mats (toạ độ ảnh này), tu_the: khớp từng người (0..1), khung_nguoi(f, d, W, H) -> K.
    ti_le: rộng/cao của khung (0 = như ảnh, <0 = tự do). Trả {khung: (x, y, w, h) 0..1, quy_tac, xoan, giai_thich}."""
    H, W = img.shape[:2]
    if not mats:
        return None
    tu_the = tu_the or [{} for _ in mats]
    # chủ thể
    chon = list(range(len(mats)))
    # độ nổi bật: mặt to + gần giữa ảnh (cô dâu chú rể thường đứng giữa)
    noi = [f["box"][2] * f["box"][3] * (1.0 - 0.6 * abs(f["box"][0] + f["box"][2] / 2 - W / 2) / (W / 2)) for f in mats]
    xep = sorted(range(len(mats)), key=lambda i: -noi[i])
    if chu_the == 1:
        doi = [i for i, f in enumerate(mats) if (f.get("vai") or "") in _DOI or (f.get("nhom") or "") in _DOI]
        if not doi:                      # chưa đăng ký vai: lấy cặp nổi bật nhất đứng cạnh nhau
            a = xep[0]
            ke = [j for j in xep[1:6] if abs(mats[j]["box"][0] - mats[a]["box"][0]) < 3.5 * mats[a]["box"][2]]
            doi = [a] + ke[:1]
        chon = doi
    elif chu_the == 2:
        chon = xep[:1]
    Ks = [khung_nguoi(f, d, W, H) for f, d in zip(mats, tu_the)]
    # kiểu khung tự động: rộng nhất mà ảnh còn chứa được
    kt = khung
    if kt == 0:
        kt = 3
        for k in (1, 2):
            if all(_nguoi(mats[i], Ks[i], k)["hop"][3] <= H * 1.01 for i in chon):
                kt = k
                break
    ng = [_nguoi(mats[i], Ks[i], kt) for i in chon]
    B = [min(n["hop"][0] for n in ng), min(n["hop"][1] for n in ng), max(n["hop"][2] for n in ng), max(n["hop"][3] for n in ng)]
    if nhan is not None:                 # bề ngang chính xác theo vùng người (Vision) trong khoảng chiều cao cần giữ
        y0b, y1b = int(max(0, B[1])), int(min(H, B[3]))
        vung = np.isin(nhan[y0b:y1b], chon)
        cot = np.nonzero(vung.any(axis=0))[0]
        if len(cot):
            B[0], B[2] = min(B[0], float(cot[0])), max(B[2], float(cot[-1]))
    B = [max(0.0, B[0]), max(0.0, B[1]), min(float(W), B[2]), min(float(H), B[3])]
    tong = sum(n["dien_tich"] for n in ng)
    mat_y = sum(n["mat"] * n["dien_tich"] for n in ng) / tong
    x_c = (B[0] + B[2]) / 2
    huong = sum(n["huong"] * n["dien_tich"] for n in ng) / tong
    qt = quy_tac
    if qt == 0:
        qt = 2 if (len(chon) >= 3 or (B[2] - B[0]) > 0.45 * W) else 1
    r = float(ti_le)
    if r == 0:
        r = W / H
    elif r < 0:                          # tự do: khung ôm chủ thể theo bố cục
        r = float(np.clip((B[2] - B[0]) * 1.25 / max(1.0, (B[3] - B[1]) * 1.12), 0.5, 2.5))
    # vị trí mục tiêu trong khung
    phia = -1 if huong > 0.15 else (1 if huong < -0.15 else (-1 if x_c < W / 2 else 1))  # -1: chủ thể bên trái
    if qt == 1:
        tx, ty = (1 / 3 if phia < 0 else 2 / 3), 1 / 3
    elif qt == 3:
        tx, ty = (0.382 if phia < 0 else 0.618), 0.382
    else:
        tx, ty = 0.5, 1 / 3
    sal = saliency(img)
    tong_sal = float(sal.sum()) if sal is not None else 0.0
    if sal is not None:
        ii = cv2.integral(sal)
    Hmax = min(float(H), W / r)
    can = max((B[3] - B[1]) / 0.86, (B[2] - B[0]) / (r * 0.92))
    Hmin = min(Hmax, max(can, 0.18 * Hmax))
    h_ly_tuong = min(Hmax, can * (1.0 if kt == 1 else 1.08))
    mat_khac = [m["box"] for j, m in enumerate(mats) if j not in chon]
    tot, kq = 1e18, None
    for Hc in np.linspace(Hmin, Hmax, 36):
        Wc = Hc * r
        x0 = float(np.clip(x_c - tx * Wc, 0, W - Wc))
        y0 = mat_y - ty * Hc
        if qt == 2 and kt == 1:          # toàn thân, chính giữa: chừa ~7% trên đầu
            y0 = B[1] - 0.07 * Hc
        y0 = float(np.clip(y0, 0, H - Hc))
        x1, y1 = x0 + Wc, y0 + Hc
        d = 3.0 * (abs((x_c - x0) / Wc - tx) + abs((mat_y - y0) / Hc - ty))
        ngoai = (max(0, x0 - B[0]) + max(0, B[2] - x1)) / max(1, B[2] - B[0]) + \
                (max(0, y0 - B[1]) + max(0, B[3] - y1)) / max(1, B[3] - B[1])
        d += 25.0 * ngoai
        for n in ng:
            if n["hop"][1] + 0.3 * (n["mat"] - n["hop"][1]) < y0:
                d += 40                                           # cắt mất đầu
            for k in n["khop"]:
                if abs(y1 - k) < 0.035 * Hc:
                    d += 1.5                                      # cắt ngang khớp
        if B[1] - y0 < 0.02 * Hc:
            d += 2.0                                              # thiếu khoảng trống trên đầu
        for bx, by, bw, bh in mat_khac:                           # cắt ngang mặt người đứng rìa khung
            if (bx < x0 < bx + bw or bx < x1 < bx + bw) and by + bh > y0 and by < y1:
                    d += 2.5
        if tong_sal > 0:
            a0, b0, a1, b1 = int(x0), int(y0), int(min(W, x1)), int(min(H, y1))
            trong = ii[b1, a1] - ii[b0, a1] - ii[b1, a0] + ii[b0, a0]
            d += (2.0 if chu_the == 0 else 0.25) * (1 - float(trong) / tong_sal)
        d += (1.2 if chu_the == 0 else 4.0) * abs(Hc - h_ly_tuong) / Hmax
        if d < tot:
            tot, kq = d, (x0 / W, y0 / H, Wc / W, Hc / H)
    # hướng xoắn ốc: tâm xoắn ở góc phía chủ thể (0: tâm trái-trên … dùng để vẽ hướng dẫn)
    xoan = (0 if phia < 0 else 1) + (0 if ty < 0.5 else 2)
    ten_k, ten_q = KHUNG[kt], QUY_TAC[qt]
    giai = {1: "mắt chủ thể trên đường 1/3 trên, chủ thể ở cột 1/3 " + ("trái" if phia < 0 else "phải") +
               ", chừa khoảng trống phía người đang hướng mặt",
            2: "chủ thể ở chính giữa khung, mắt khoảng 1/3 trên, đủ khoảng trống trên đầu",
            3: "chủ thể tại điểm tỉ lệ vàng (tâm xoắn ốc) " + ("bên trái" if phia < 0 else "bên phải")}[qt]
    return {"khung": [round(float(v), 4) for v in kq], "quy_tac": qt, "kieu_khung": kt, "xoan": xoan,
            "giai_thich": f"{ten_q} · {ten_k}: {giai}; không cắt ngang khớp, giữ trọn " +
                          ("mọi người" if chu_the == 0 else CHU_THE[chu_the].lower()) + "."}
