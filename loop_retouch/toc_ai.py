#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
toc_ai.py – TÓC: che chân tóc thưa (bản sửa) + DỌN TÓC GÃY (tóc con, sợi tóc bay quanh đầu và trên trán).

Che chân tóc thưa – lỗi bản cũ: vùng "đỉnh đầu" là hình bầu dục đặt theo trục ảnh, nên tường / trần sáng sau đầu
cũng bị coi là "da đầu lộ" và phủ màu tóc lên -> mảng tóc đặt lệch khỏi đầu. Bản mới:
  - chỉ phủ chỗ da đầu nằm TRONG khối tóc (khối tóc của phân vùng, đóng kín bằng phép đóng hình thái): ngôi rẽ,
    chỗ tóc thưa ở đỉnh, chân tóc trán lấm tấm. Nền phía sau đầu nằm ngoài khối tóc nên không bao giờ bị phủ;
  - vùng đầu xoay theo trục mặt (người nghiêng đầu vẫn đúng);
  - màu tóc lấy từ tóc NGAY CẠNH (không phải trung bình cả đầu), giữ lại vân sợi tóc.
Dọn tóc gãy: sợi tóc mảnh là cấu trúc hẹp hơn vài điểm ảnh -> phép đóng (sợi tối trên nền sáng) / mở (sợi sáng
trên nền tối) theo cỡ sợi xoá chúng mà giữ nền. Chỉ làm ở dải quanh khối tóc chính (ngoài viền tóc) và trên trán
(trên lông mày), bỏ qua chỗ nền có hoa văn rõ (để không xoá chi tiết nền), viền khối tóc chính được giữ.
"""
import cv2
import numpy as np

THANH = [("don_toc", 0), ("don_toc_tran", 0)]

_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
         148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
_MAY = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46, 300, 293, 334, 296, 336, 285, 295, 282, 283, 276]


def _truc(lm):
    """(tâm trán, véc-tơ lên, véc-tơ ngang, rộng mặt, cao mặt) theo trục mặt."""
    len_ = lm[10] - lm[152]
    fh = float(np.linalg.norm(len_)) + 1e-6
    u = len_ / fh
    r = np.array([-u[1], u[0]], np.float32)
    if (lm[454] - lm[234]) @ r < 0:
        r = -r
    fw = float(np.linalg.norm(lm[454] - lm[234])) + 1e-6
    return u.astype(np.float32), r, fw, fh


def _poly(mk, pts, v=1.0):
    cv2.fillPoly(mk, [np.round(pts).astype(np.int32)], v)


def _khung(lm, W, H, fw, fh, tren=0.9, ngang=0.85, duoi=0.25):
    xs, ys = lm[:, 0], lm[:, 1]
    x0, x1 = int(max(0, xs.min() - ngang * fw * 0.6)), int(min(W, xs.max() + ngang * fw * 0.6))
    y0, y1 = int(max(0, ys.min() - tren * fh)), int(min(H, ys.max() + duoi * fh))
    return x0, y0, x1, y1


def che_hoi(out, mats, p_chung, tham_so_mat, phan_vung):
    """Thay cho lõi. phan_vung(f, x0, y0, x1, y1, loai) -> mặt nạ 0..1 hoặc None."""
    if not any(tham_so_mat(p_chung, f).get("che_hoi") for f in mats):
        return out
    H, W = out.shape[:2]
    out = out.copy()
    for f in mats:
        v = tham_so_mat(p_chung, f).get("che_hoi", 0) / 100
        lm = f.get("lm")
        if not v or lm is None:
            continue
        lm = np.asarray(lm, np.float32)
        u, r, fw, fh = _truc(lm)
        x0, y0, x1, y1 = _khung(lm, W, H, fw, fh, tren=0.8, duoi=-0.3)
        if x1 - x0 < 12 or y1 - y0 < 12:
            continue
        roi = out[y0:y1, x0:x1]
        lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
        h, w = lab.shape[:2]
        o = lm - [x0, y0]
        # vùng đầu: nửa trên hình bầu dục XOAY theo trục mặt, trừ khuôn mặt
        tam = o[10] - u * 0.05 * fh
        Yg, Xg = np.mgrid[0:h, 0:w].astype(np.float32)
        dx, dy = Xg - tam[0], Yg - tam[1]
        a_len, a_ngang = dx * u[0] + dy * u[1], dx * r[0] + dy * r[1]
        dau = ((a_ngang / (0.68 * fw)) ** 2 + (a_len / (0.85 * fh)) ** 2 <= 1) & (a_len > -0.35 * fh)
        mat = np.zeros((h, w), np.float32)
        _poly(mat, o[_OVAL])
        # chừa dải trán sát viền tóc (phân vùng tóc thô hay lấn xuống trán): đó là việc của "Hạ chân tóc"
        kt = max(3, int(0.24 * fh)) | 1
        dau = dau.astype(np.float32) * (1 - cv2.dilate(mat, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kt, kt))))
        toc = phan_vung(f, x0, y0, x1, y1, (1,))
        L = lab[..., 0]
        if toc is None or (toc * dau).sum() < 20:
            if not (dau > 0.5).any():
                continue
            Lt = float(np.percentile(L[dau > 0.5], 30))
            toc = ((L < Lt + 12) * dau).astype(np.float32)
        toc = toc * dau
        # khối tóc kín: đóng các lỗ (ngôi, chỗ thưa) – nền ngoài đầu nằm ngoài khối này
        k = max(3, int(fw * 0.08)) | 1                         # chỉ khe hẹp (ngôi, chỗ thưa) – không lấp chỗ lõm rộng
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        khoi = cv2.morphologyEx((toc > 0.5).astype(np.uint8), cv2.MORPH_CLOSE, ker)
        cnt, _ = cv2.findContours(khoi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        khoi = np.zeros_like(khoi)
        cv2.drawContours(khoi, cnt, -1, 1, -1)
        khoi = cv2.erode(khoi, np.ones((3, 3), np.uint8)).astype(np.float32) * dau
        if not ((toc > 0.5).any() and khoi.any()):
            continue
        Lt = float(np.median(L[toc > 0.5]))
        # da đầu: sáng hơn tóc VÀ có sắc da (hơi hồng / vàng) – ánh bóng trên tóc đen gần như không màu, không bị phủ
        sac = np.clip((np.hypot(lab[..., 1] - 128, lab[..., 2] - 128) - 6) / 8, 0, 1)
        lo = np.clip((L - Lt - 10) / 22, 0, 1) * sac * khoi * (1 - toc * 0.3)
        tho = lo
        lo = cv2.GaussianBlur(cv2.dilate(lo, np.ones((3, 3), np.uint8)), (0, 0), max(0.8, fw * 0.006))
        if lo.max() < 0.02:
            continue
        # màu tóc NGAY CẠNH (nội suy từ tóc lân cận, bán kính nhỏ) – không lấy chính chỗ da đầu lộ
        sg = max(1.0, fw * 0.07)
        tt = ((toc > 0.5) & (tho < 0.1)).astype(np.float32)
        wt = cv2.GaussianBlur(tt, (0, 0), sg) + 1e-4
        mau = np.stack([cv2.GaussianBlur(lab[..., c] * tt, (0, 0), sg) / wt for c in range(3)], -1)
        ct = L - cv2.GaussianBlur(L, (0, 0), max(0.6, fw * 0.01))
        moi = np.dstack([mau[..., 0] + 0.35 * ct, mau[..., 1], mau[..., 2]])
        kk = np.clip(lo * v * np.clip(wt / 0.15, 0, 1), 0, 1)[..., None]      # xa tóc quá thì không bịa màu
        lab = lab * (1 - kk) + moi * kk
        out[y0:y1, x0:x1] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    return out


def don_toc(out, mats, p_chung, tham_so_mat, phan_vung):
    """Dọn tóc gãy quanh đầu (don_toc) và trên trán (don_toc_tran)."""
    qs = [tham_so_mat(p_chung, f) for f in mats]
    if not any(q.get("don_toc") or q.get("don_toc_tran") for q in qs):
        return out
    H, W = out.shape[:2]
    kq = out.copy()
    for f, q in zip(mats, qs):
        v, vt = q.get("don_toc", 0) / 100, q.get("don_toc_tran", 0) / 100
        lm = f.get("lm")
        if not (v or vt) or lm is None:
            continue
        lm = np.asarray(lm, np.float32)
        u, r, fw, fh = _truc(lm)
        x0, y0, x1, y1 = _khung(lm, W, H, fw, fh, tren=1.0, ngang=1.2, duoi=0.6)
        if x1 - x0 < 16 or y1 - y0 < 16:
            continue
        roi = kq[y0:y1, x0:x1]
        h, w = roi.shape[:2]
        o = lm - [x0, y0]
        toc = phan_vung(f, x0, y0, x1, y1, (1,))
        if toc is None or toc.sum() < 30:
            continue
        # cỡ sợi tóc theo cỡ mặt; khối tóc chính = phân vùng đã làm trơn (bỏ phần sợi lòa xòa)
        ks = max(3, int(round(fw * 0.022))) | 1
        sg = max(1.0, fw * 0.025)
        chinh = (cv2.GaussianBlur(toc, (0, 0), sg) > 0.55).astype(np.uint8)
        chinh = cv2.morphologyEx(chinh, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ks * 2 + 1,) * 2))
        vung = np.zeros((h, w), np.float32)
        if v:
            # = giãn khối tóc bán kính fw/4 (nhân elip ~fw/2). Mặt lớn (cận mặt 1700 px) nhân ~850 px làm phép giãn mất
            # 13 giây; khoảng cách tới khối tóc (distance transform) cho cùng kết quả trong vài chục mili-giây
            ngoai = (cv2.distanceTransform((1 - chinh).astype(np.uint8), cv2.DIST_L2, 5) <= (int(fw * 0.5) | 1) / 2).astype(np.uint8)
            sat = cv2.dilate(chinh, np.ones((3, 3), np.uint8))
            mat = np.zeros((h, w), np.uint8)
            _poly(mat, o[_OVAL])
            vung = np.maximum(vung, ((ngoai > 0) & (sat == 0) & (mat == 0)).astype(np.float32) * v)
        if vt:                                                 # trán: trong viền mặt, trên lông mày một khoảng
            tran = np.zeros((h, w), np.float32)
            _poly(tran, o[_OVAL])
            Yg, Xg = np.mgrid[0:h, 0:w].astype(np.float32)
            may = o[_MAY].mean(0) + u * 0.07 * fh
            tren = ((Xg - may[0]) * u[0] + (Yg - may[1]) * u[1]) > 0
            vung = np.maximum(vung, tran * tren * vt)
        if vung.max() <= 0:
            continue
        g = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY).astype(np.float32)
        ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ks, ks))
        dong, mo = cv2.morphologyEx(roi, cv2.MORPH_CLOSE, ker), cv2.morphologyEx(roi, cv2.MORPH_OPEN, ker)
        toi = cv2.morphologyEx(g, cv2.MORPH_CLOSE, ker) - g          # sợi tối trên nền sáng
        sang = g - cv2.morphologyEx(g, cv2.MORPH_OPEN, ker)          # sợi sáng trên nền tối
        soi = np.clip((np.maximum(toi, sang) - 5) / 12, 0, 1)
        # nền có hoa văn rõ (hoa, chữ, đèn) -> bỏ qua để không xoá chi tiết nền
        nen = cv2.GaussianBlur(cv2.cvtColor(dong, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.0)
        gx, gy = cv2.Sobel(nen, cv2.CV_32F, 1, 0), cv2.Sobel(nen, cv2.CV_32F, 0, 1)
        phang = np.clip(1.6 - cv2.GaussianBlur(np.hypot(gx, gy), (0, 0), ks) / 18, 0, 1)
        m = cv2.dilate(soi * vung * phang, np.ones((3, 3), np.uint8))
        m = cv2.GaussianBlur(m, (0, 0), 0.8)[..., None]
        if m.max() < 0.02:
            continue
        thay = np.where((toi >= sang)[..., None], dong, mo).astype(np.float32)
        thay = cv2.GaussianBlur(thay, (0, 0), 0.6)
        kq[y0:y1, x0:x1] = np.clip(roi * (1 - m) + thay * m + 0.5, 0, 255).astype(np.uint8)
    return kq
