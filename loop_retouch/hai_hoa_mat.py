#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hai_hoa_mat.py – HÀI HOÀ ĐỘ SÁNG MẶT (trang điểm đậm, cô dâu "mặt trắng hơn cổ").

Vì sao: phấn nền sáng + đèn flash -> mặt cô dâu (và người trang điểm đậm) sáng, xám hơn hẳn cổ, vai và những người
đứng cạnh; sau khi áp màu / làm sáng da thì mặt là chỗ sáng nhất ảnh, lệch "mặt nạ".
Cách làm từng mặt:
  1. Đo da mặt (2 má + trán, đã co vào trong) và da cổ / ngực / vai của CHÍNH người đó (phần sáng của da thân ngay dưới
     cằm – cổ thường nằm trong bóng cằm nên lấy phần được chiếu sáng), cùng mức sáng chung của các mặt khác.
  2. Mức chấp nhận: mặt được sáng hơn da thân ~4 L*, hơn mặt người khác theo vai (cô dâu +4), nhưng không quá mức
     đẹp của vai (cô dâu 76, nữ 71…), và không bao giờ hạ dưới mức đẹp − 4. Chỉ khi VƯỢT mức này mới hạ, hạ nhiều hơn ở chỗ sáng nhất (lấy lại chi tiết phấn bị cháy),
     giữ khối sáng tối và vân da.
  3. Màu: phấn làm mặt xám / trắng bệch -> kéo nhẹ màu trung bình của mặt về màu da cổ (giới hạn ±4).
"""
import cv2
import numpy as np

THANH = [("hh_mat", 0)]
_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
         148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
L_DEP = {"co_dau": 76, "cap_doi": 74, "nu": 71, "tre_em": 72, "nu_lon": 68, "chu_re": 67, "bo_me": 66, "nam": 65,
         "nam_lon": 63}
CONG_VAI = {"co_dau": 4, "cap_doi": 3, "nu": 2}


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)


def _khung(f, W, H, them=0.25, duoi=0.0):
    x, y, w, h = f["box"]
    return (int(max(0, x - w * them)), int(max(0, y - h * them)), int(min(W, x + w * (1 + them))),
            int(min(H, y + h * (1 + them + duoi))))


def do(out, mats, da_mat, da_than):
    """Mỗi mặt: dict(Lf, af, bf, Lb, ab, bb) hoặc None. da_mat / da_than(W, H) -> mặt nạ 0..1."""
    H, W = out.shape[:2]
    mk_mat = np.clip(da_mat(W, H), 0, 1)
    mk_than = da_than(W, H)
    kq = []
    for f in mats:
        x0, y0, x1, y1 = _khung(f, W, H, 0.1)
        m = mk_mat[y0:y1, x0:x1]
        if f.get("lm") is not None:                        # chỉ mặt của người này (tránh mặt bên cạnh)
            o = np.zeros_like(m)
            cv2.fillPoly(o, [np.round(np.asarray(f["lm"])[_OVAL] - [x0, y0]).astype(np.int32)], 1.0)
            m = m * o
        e = max(3, int(f["box"][2] * 0.08)) | 1
        m = cv2.erode((m > 0.5).astype(np.uint8), np.ones((e, e), np.uint8)) > 0
        if m.sum() < 30:
            kq.append(None)
            continue
        lab = _lab(out[y0:y1, x0:x1])
        Lf = float(np.percentile(lab[..., 0][m], 60))
        d = {"Lf": Lf, "af": float(np.median(lab[..., 1][m])), "bf": float(np.median(lab[..., 2][m])), "Lb": None}
        if mk_than is not None:
            x, y, w, h = f["box"]
            bx0, bx1 = int(max(0, x - 0.8 * w)), int(min(W, x + 1.8 * w))
            by0, by1 = int(max(0, y + 1.0 * h)), int(min(H, y + 2.4 * h))
            if bx1 - bx0 > 4 and by1 - by0 > 4:
                mb = mk_than[by0:by1, bx0:bx1] > 0.6
                if mb.sum() > max(40, 0.15 * m.sum()):
                    lb = _lab(out[by0:by1, bx0:bx1])
                    Lv = lb[..., 0][mb]
                    sang = Lv >= np.percentile(Lv, 40)                    # phần da thân được chiếu sáng
                    d.update(Lb=float(np.percentile(Lv, 75)), ab=float(np.median(lb[..., 1][mb][sang])),
                             bb=float(np.median(lb[..., 2][mb][sang])))
        kq.append(d)
    return kq


def muc_ha(i, ds, mats, k):
    """L* cần hạ (âm) cho mặt i."""
    d = ds[i]
    if d is None or k <= 0:
        return 0.0
    loai = mats[i].get("vai") or mats[i].get("nhom") or ""
    loai = {"bo_me_co_dau": "bo_me", "bo_me_chu_re": "bo_me"}.get(loai, loai)
    muc = []
    if d["Lb"] is not None:
        muc.append(d["Lb"] + 4)
    khac = [x["Lf"] for j, x in enumerate(ds) if j != i and x is not None]
    if len(khac) >= 2:
        muc.append(float(np.median(khac)) + CONG_VAI.get(loai, 0) + 2)
    tran = L_DEP.get(loai, 69)                      # mức đẹp theo vai là trần: mặt không nên sáng hơn mức này
    # nhóm có nhiều người: mặt chỉ nên nổi hơn người khác vừa phải (Evoto: cô dâu ~ +2..6) kể cả dưới mức đẹp
    T = max(min(max(muc), tran) if muc else tran, tran - (8 if len(khac) >= 2 else 4))
    vuot = d["Lf"] - T
    return -float(min(max(vuot, 0) * 0.85, 14) * k) if vuot > 0 else 0.0


def ap(out, mats, p, tham_so_mat, da_mat, da_than):
    qs = [tham_so_mat(p, f) for f in mats]
    if not any(q.get("hh_mat") for q in qs):
        return out
    H, W = out.shape[:2]
    ds = do(out, mats, da_mat, da_than)
    mk_mat = np.clip(da_mat(W, H), 0, 1)
    kq = out
    for i, (f, q) in enumerate(zip(mats, qs)):
        k = q.get("hh_mat", 0) / 100
        dL = muc_ha(i, ds, mats, k)
        if dL > -0.3:
            continue
        x0, y0, x1, y1 = _khung(f, W, H, 0.25)
        lab = _lab(kq[y0:y1, x0:x1])
        m = mk_mat[y0:y1, x0:x1].copy()
        if f.get("lm") is not None:
            o = np.zeros_like(m)
            cv2.fillPoly(o, [np.round(np.asarray(f["lm"])[_OVAL] - [x0, y0]).astype(np.int32)], 1.0)
            o = cv2.dilate(o, np.ones((max(3, int(f["box"][2] * 0.06)) | 1,) * 2, np.uint8))
            m = m * o
        m = cv2.GaussianBlur(m, (0, 0), max(1.0, f["box"][2] * 0.04))
        L = lab[..., 0]
        nen = cv2.GaussianBlur(L, (0, 0), max(1.0, f["box"][2] * 0.03))
        d = ds[i]
        w_sang = 0.55 + 0.45 * np.clip((nen - (d["Lf"] - 12)) / 18, 0, 1)   # chỗ sáng nhất hạ nhiều hơn
        # chỗ đã cháy mất chi tiết (gần trắng, không còn màu): hạ xuống chỉ thành mảng xám phẳng -> để yên
        sac = np.hypot(lab[..., 1], lab[..., 2])
        w_sang *= 1 - np.clip((nen - 92) / 5, 0, 1) * np.clip((8 - sac) / 6, 0, 1)
        lab[..., 0] = np.clip(L + dL * w_sang * m, 0, 100)
        if d["Lb"] is not None:
            t = min(1.0, -dL / 6) * 0.5 * k
            lab[..., 1] += np.clip(d["ab"] - d["af"], -4, 4) * t * m
            lab[..., 2] += np.clip(d["bb"] - d["bf"], -4, 4) * t * m
        if kq is out:
            kq = out.copy()
        kq[y0:y1, x0:x1] = (np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR), 0, 1) * 255 + 0.5).astype(np.uint8)
    return kq
