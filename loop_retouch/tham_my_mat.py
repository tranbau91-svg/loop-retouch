#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tham_my_mat.py – THẨM MỸ KHUÔN MẶT: hạ chân tóc, thu trán (thái dương), AI cân tỉ lệ 3 phần mặt.

Nguyên tắc thẩm mỹ dùng (chuẩn tỉ lệ mặt cổ điển, dùng trong phẫu thuật thẩm mỹ & trang điểm):
  - Ba phần mặt theo chiều dọc bằng nhau: chân tóc -> giữa hai mày (glabella) ≈ giữa mày -> chân mũi ≈ chân mũi -> cằm.
    Phần trên (trán) dài hơn hai phần kia là lý do mặt trông "to, già": cô dâu búi tóc cao, chải ngược, viền tóc bị
    kéo căng / xén lộ trán.
  - Trán (khoảng hai thái dương) nên hẹp hơn chiều ngang gò má (~85–90 %): mặt trái xoan / trái tim mềm mại.
Cách làm: đo chân tóc thật trên trục mặt (phân vùng tóc dọc giữa trán; không có thì theo độ sáng), so với phần giữa
mặt -> lượng cần hạ. Phép uốn mềm dọc TRỤC MẶT (đúng cả khi nghiêng đầu): viền tóc trượt xuống, trán co lại, lông
mày và mắt đứng yên, tóc phía trên giãn nhẹ rồi êm dần về 0 -> nền ngoài vùng đầu không bị kéo.
Thu trán: ép ngang nhẹ vùng thái dương về giữa (trên lông mày), gò má giữ nguyên.
"""
import cv2
import numpy as np

THANH = [("ha_chan_toc", 0), ("thu_tran", 0), ("ty_le_mat", 0)]
_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
         148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]


def _muot(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _truc(lm):
    d = lm[10] - lm[152]
    u = d / (np.linalg.norm(d) + 1e-6)
    r = np.array([-u[1], u[0]], np.float32)
    if (lm[454] - lm[234]) @ r < 0:
        r = -r
    return u.astype(np.float32), r, float(np.linalg.norm(lm[454] - lm[234])) + 1e-6


def do_ty_le(img, f, phan_vung):
    """Đo trên trục mặt (px): dict(tren = chân tóc -> giữa mày, giua = giữa mày -> chân mũi, duoi = chân mũi -> cằm,
    co_toc = có đo được chân tóc thật hay không)."""
    lm = np.asarray(f["lm"], np.float32)
    u, r, fw = _truc(lm)
    G = lm[9]
    giua = float((G - lm[2]) @ u)
    duoi = float((lm[2] - lm[152]) @ u)
    t10 = float((lm[10] - G) @ u)
    H, W = img.shape[:2]
    ts = np.arange(0.3 * t10, 2.2 * max(giua, t10), max(1.0, giua / 60))
    ss = np.linspace(-0.12 * fw, 0.12 * fw, 7)
    P = G[None, None] + ts[:, None, None] * u + ss[None, :, None] * r
    x0, y0 = int(max(0, P[..., 0].min() - 2)), int(max(0, P[..., 1].min() - 2))
    x1, y1 = int(min(W, P[..., 0].max() + 3)), int(min(H, P[..., 1].max() + 3))
    tren, co = 1.15 * t10, False
    if x1 - x0 > 2 and y1 - y0 > 2:
        xi = np.clip(np.round(P[..., 0]).astype(int) - x0, 0, x1 - x0 - 1)
        yi = np.clip(np.round(P[..., 1]).astype(int) - y0, 0, y1 - y0 - 1)
        toc = phan_vung(f, x0, y0, x1, y1, (1,))
        if toc is not None and toc.any():
            v = np.median(toc[yi, xi], 1)
        else:                                                    # không có phân vùng: tóc tối hơn da trán rõ
            L = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32) / 2.55
            Lv = np.median(L[yi, xi], 1)
            da = float(np.median(Lv[ts < 0.8 * t10])) if (ts < 0.8 * t10).any() else float(Lv[0])
            v = (Lv < da - 18).astype(np.float32)
        # chân tóc = điểm đầu tiên có tóc liên tục (≥ 3 mẫu) phía trên điểm trán mốc 10 * 0.6
        ok = (v > 0.5) & (ts > 0.6 * t10)
        for i in range(len(ts) - 2):
            if ok[i] and ok[i + 1] and ok[i + 2]:
                tren, co = float(ts[i]), True
                break
    return {"tren": tren, "giua": giua, "duoi": duoi, "co_toc": co, "fw": fw}


def ap(out, mats, p, tham_so_mat, phan_vung, anh_do=None):
    """Uốn trán / chân tóc từng mặt. anh_do: ảnh để đo chân tóc (mặc định = out)."""
    qs = [tham_so_mat(p, f) for f in mats]
    if not any(q.get("ha_chan_toc") or q.get("thu_tran") or q.get("ty_le_mat") for q in qs):
        return out
    H, W = out.shape[:2]
    anh_do = out if anh_do is None or anh_do.shape[:2] != (H, W) else anh_do
    kq = out
    for f, q in zip(mats, qs):
        lm = f.get("lm")
        if lm is None or not (q.get("ha_chan_toc") or q.get("thu_tran") or q.get("ty_le_mat")):
            continue
        lm = np.asarray(lm, np.float32)
        u, r, fw = _truc(lm)
        d = do_ty_le(anh_do, f, phan_vung)
        th = max(d["tren"], 1.0)
        D = q.get("ha_chan_toc", 0) / 100 * 0.18 * th
        if q.get("ty_le_mat") and d["co_toc"]:                  # AI: kéo phần trán về bằng phần giữa mặt
            nu = (f.get("vai") or f.get("nhom") or "") in ("co_dau", "nu", "nu_lon", "cap_doi", "tre_em")
            D += q["ty_le_mat"] / 100 * max(0.0, th - (0.92 if nu else 1.0) * d["giua"])   # nữ: trán ngắn hơn chút
        D = float(min(D, 0.32 * th))
        kt = q.get("thu_tran", 0) / 100 * 0.10
        if D < 0.5 and not kt:
            continue
        G = lm[9]
        R = 0.7 * th + D
        # khung chứa vùng uốn
        goc = [G + a * u + b * r for a in (-0.1 * th, th + R + 0.1 * th) for b in (-0.95 * fw, 0.95 * fw)]
        goc = np.array(goc)
        x0, y0 = int(max(0, goc[:, 0].min() - 4)), int(max(0, goc[:, 1].min() - 4))
        x1, y1 = int(min(W, goc[:, 0].max() + 5)), int(min(H, goc[:, 1].max() + 5))
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        Yg, Xg = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        t = (Xg - G[0]) * u[0] + (Yg - G[1]) * u[1]
        s = (Xg - G[0]) * r[0] + (Yg - G[1]) * r[1]
        dt = np.zeros_like(t)
        ds = np.zeros_like(s)
        if D >= 0.5:
            moi = th - D                                         # vị trí chân tóc mới
            a = np.where(t < moi, _muot(t / max(moi, 1)), 1 - _muot((t - moi) / (R + D)))
            a *= (t > 0)
            ws = 1 - _muot((np.abs(s) - 0.45 * fw) / (0.35 * fw))
            dt = D * a * ws
        if kt:
            wt = _muot(t / (0.3 * th)) * (1 - _muot((t - th) / (0.7 * th)))
            sa = np.abs(s)
            wsl = _muot((sa - 0.2 * fw) / (0.25 * fw)) * (1 - _muot((sa - 0.65 * fw) / (0.3 * fw)))
            ds = s * kt * wt * wsl
        mx = Xg + dt * u[0] + ds * r[0]                            # điểm đích lấy màu từ xa hơn -> nội dung dồn vào
        my = Yg + dt * u[1] + ds * r[1]
        o = kq[y0:y1, x0:x1]
        uon = cv2.remap(kq, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if kq is out:
            kq = out.copy()
        kq[y0:y1, x0:x1] = uon if uon.shape == o.shape else o
    return kq
