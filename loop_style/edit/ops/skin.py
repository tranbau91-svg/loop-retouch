"""Retouch da khuôn mặt: làm mịn giữ texture, xoá mụn/đốm, đều màu da, giảm quầng thâm, giảm bóng dầu, sáng da.

AI: Face Landmarker (định vị 478 điểm). Xử lý ảnh: tách tần số (Gaussian), guided filter (giữ cạnh), phát hiện đốm
bằng độ chênh với nền cục bộ, chữa đốm bằng nền cục bộ + texture gốc. Mắt, lông mày, môi bị loại khỏi mặt nạ ->
không bao giờ bị làm mịn hay đổi màu; không có biến dạng hình học nên không đổi nét mặt.
Mọi bán kính tính theo bề rộng khuôn mặt (px) -> preview và export cho cùng kết quả.
"""
from __future__ import annotations

import cv2
import numpy as np

from ...regions import lab_to_rgb, rgb_to_lab, smoothstep
from ...vision import face as F
from .base import Operation, OpError, Param


def _guided(guide: np.ndarray, src: np.ndarray, r: float, eps: float) -> np.ndarray:
    r = max(1, int(round(r)))
    return cv2.ximgproc.guidedFilter(guide.astype(np.float32), src.astype(np.float32), r, eps)


def feature_mask(shape_hw, pts: np.ndarray, fw: float, grow: float = 1.0) -> np.ndarray:
    """Mắt, lông mày, môi (nới rộng theo grow) – vùng tuyệt đối không retouch da."""
    feats = np.zeros(shape_hw, np.float32)
    for idx, g in ((F.RIGHT_EYE, 0.035), (F.LEFT_EYE, 0.035), (F.RIGHT_BROW, 0.02), (F.LEFT_BROW, 0.02),
                   (F.LIPS_OUTER, 0.02)):
        feats = np.maximum(feats, F.dilate(F.poly_mask(shape_hw, pts, idx), g * grow * fw))
    return feats


def face_skin_mask(shape_hw, pts: np.ndarray, fw: float, lab: np.ndarray | None = None) -> np.ndarray:
    """Mặt nạ da mặt (0..1): oval mặt trừ mắt, lông mày, môi; giao với mô hình màu da lấy từ hai má."""
    oval = F.poly_mask(shape_hw, pts, F.FACE_OVAL)
    feats = feature_mask(shape_hw, pts, fw)
    m = oval * (1 - feats)
    if lab is not None:
        # màu da tham chiếu: vùng tròn quanh hai má + trán
        samp = np.zeros(shape_hw, np.uint8)
        for i, rr in ((F.CHEEK_R, 0.07), (F.CHEEK_L, 0.07), (F.FOREHEAD, 0.05)):
            c = tuple(int(v) for v in pts[i].round())
            cv2.circle(samp, c, max(2, int(rr * fw)), 1, -1)
        samp = samp.astype(bool) & (m > 0.5)
        if samp.sum() > 30:
            X = lab[samp][:, [1, 2, 0]].astype(np.float64)
            X[:, 2] *= 0.35
            mu = np.median(X, axis=0)
            cov = np.cov(X, rowvar=False) + np.diag([4.0, 4.0, 6.0])
            inv = np.linalg.inv(cov)
            D = np.stack([lab[..., 1], lab[..., 2], lab[..., 0] * 0.35], -1).reshape(-1, 3) - mu
            d2 = np.einsum("ij,jk,ik->i", D, inv, D).reshape(shape_hw)
            like = (1 - smoothstep(9.0, 20.0, d2)).astype(np.float32)        # loại tóc, tay, kính, phụ kiện
            # Mặt nghiêng: má phía xa và mép mặt nằm ngoài oval landmark -> mở rộng sang da CÙNG MÀU sát oval
            # (chặt hơn trong oval) để không tạo vệt lệch tông ở sống mũi / viền mặt.
            near = F.feather(F.dilate(oval, 0.16 * fw), 0.04 * fw)
            strict = (1 - smoothstep(5.0, 11.0, d2)).astype(np.float32)
            m = np.maximum(oval * like, near * strict) * (1 - feats)
    # làm mềm viền nhưng không để phần mềm tràn vào mắt / môi / lông mày
    return F.feather(m, max(1.0, 0.012 * fw)) * (1 - feature_mask(shape_hw, pts, fw, 0.3))


def under_eye_mask(shape_hw, pts: np.ndarray, fw: float) -> np.ndarray:
    m = np.zeros(shape_hw, np.float32)
    for lid, eye in ((F.RIGHT_LOWER_LID, F.RIGHT_EYE), (F.LEFT_LOWER_LID, F.LEFT_EYE)):
        p = pts[lid]
        ew = float(np.linalg.norm(p[0] - p[-1]))
        low = p + np.array([0, 0.42 * ew], np.float32)
        poly = np.vstack([p, low[::-1]]).round().astype(np.int32)
        mm = np.zeros(shape_hw, np.uint8)
        cv2.fillPoly(mm, [poly], 1, lineType=cv2.LINE_AA)
        mm = mm.astype(np.float32) * (1 - F.dilate(F.poly_mask(shape_hw, pts, eye), 0.02 * fw))
        m = np.maximum(m, mm)
    return F.feather(m, 0.03 * fw) * (1 - feature_mask(shape_hw, pts, fw, 0.3))


class SkinOp(Operation):
    key = "skin"
    label = "Da mặt"
    PARAMS = (
        Param("smooth", "Làm mịn da", 0.0, 0.0, 100.0, section="Da", tip="Giảm loang lổ / nếp nhỏ, giữ lỗ chân lông"),
        Param("texture", "Chi tiết bề mặt da", 0.0, -100.0, 100.0, section="Da",
              tip="Âm: mịn hơn (mất lỗ chân lông). Dương: tăng chi tiết."),
        Param("blemish", "Xoá mụn / đốm", 0.0, 0.0, 100.0, section="Da"),
        Param("even_tone", "Đều màu da", 0.0, 0.0, 100.0, section="Da"),
        Param("dark_circles", "Giảm quầng thâm mắt", 0.0, 0.0, 100.0, section="Da"),
        Param("shine", "Giảm bóng dầu", 0.0, 0.0, 100.0, section="Da"),
        Param("brightness", "Sáng da", 0.0, -50.0, 50.0, section="Da", tip="Giới hạn tối đa +6 L* để giữ da tự nhiên"),
        Param("faces", "Áp dụng cho", "all", kind="choice", choices=("all", "largest"), section="Khuôn mặt",
              analysis=True),
        Param("body", "Mịn da toàn thân (cổ, vai, tay)", 0.0, 0.0, 100.0, section="Da toàn thân",
              tip="Cần mô hình Selfie Multiclass; chỉ tác động vùng da người, không đụng quần áo/tóc/nền"),
    )
    FACE_KEYS = ("smooth", "texture", "blemish", "even_tone", "dark_circles", "shine", "brightness")

    def is_identity(self, p):
        return all(p[k] == 0 for k in self.FACE_KEYS) and p["body"] == 0

    def analysis_key(self, p):
        return (("faces", p["faces"]), ("body_on", p["body"] > 0))

    def analyze(self, rgb, p, ctx):
        from ...vision import body as B
        face_on = any(p[k] != 0 for k in self.FACE_KEYS)
        faces, body = [], None
        if face_on:
            if not F.available():
                raise OpError("Thiếu mô hình Face Landmarker (face_landmarker.task) – không retouch da được.")
            faces = F.detect_cached(rgb, ctx)
            if not faces:
                raise OpError("Không tìm thấy khuôn mặt đủ lớn để retouch da.")
            faces = faces[:1] if p["faces"] == "largest" else faces
        if p["body"] > 0:
            if not B.seg_available():
                raise OpError("Thiếu mô hình Selfie Multiclass – không làm mịn da toàn thân được.")
            seg = B.segment(rgb)
            body = np.clip(seg["body_skin"] - 0.5 * seg.get("clothes", 0), 0, 1).astype(np.float32)
        return {"faces": faces, "body": body}

    def apply(self, rgb, p, state):
        if isinstance(state, list):            # tương thích: state là danh sách khuôn mặt
            state = {"faces": state, "body": None}
        faces = state["faces"]
        out = np.array(rgb, dtype=np.float32, copy=True)
        h, w = rgb.shape[:2]
        if state["body"] is not None and p["body"] > 0:
            out = self._body(out, state["body"], faces, p["body"] / 100.0)
        for face in faces:
            x0, y0, x1, y1 = face.bbox_px(w, h)
            if x1 - x0 < 8 or y1 - y0 < 8:
                continue
            pts = face.px(w, h) - np.array([x0, y0], np.float32)
            fw = face.width_px(w, h)
            out[y0:y1, x0:x1] = self._retouch(out[y0:y1, x0:x1], pts, fw, p)
        return out

    def _body(self, img, mask_small, faces, k):
        """Da cổ/vai/tay: guided filter trên L*, a*, b* trong mặt nạ da người (mặt do bước khuôn mặt xử lý riêng)."""
        h, w = img.shape[:2]
        m = cv2.resize(mask_small, (w, h), interpolation=cv2.INTER_LINEAR)
        m = cv2.GaussianBlur(m, (0, 0), max(1.0, 0.002 * max(h, w)))
        for f in faces:                       # tránh xử lý chồng lên vùng mặt
            x0, y0, x1, y1 = f.bbox_px(w, h, pad=0.0)
            m[y0:y1, x0:x1] *= 0.0
        ys, xs = np.nonzero(m > 0.02)
        if len(ys) == 0:
            return img
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        crop = img[y0:y1, x0:x1]
        mm = m[y0:y1, x0:x1]
        scale = faces[0].width_px(w, h) if faces else 0.12 * max(h, w)
        lab = rgb_to_lab(crop)
        L = lab[..., 0]
        base = cv2.GaussianBlur(L, (0, 0), max(0.7, 0.0045 * scale))
        fine = L - base
        sm = _guided(base, base, 0.06 * scale, 30.0)
        a_s = _guided(base, lab[..., 1], 0.06 * scale, 25.0)
        b_s = _guided(base, lab[..., 2], 0.06 * scale, 25.0)
        wgt = (mm * k)
        newL = L + ((sm + fine) - L) * wgt
        new = lab_to_rgb(np.dstack([np.clip(newL, 0, 100), lab[..., 1] + (a_s - lab[..., 1]) * wgt * 0.7,
                                    lab[..., 2] + (b_s - lab[..., 2]) * wgt * 0.7]).astype(np.float32))
        out = img.copy()
        out[y0:y1, x0:x1] = np.where((mm > 0.02)[..., None], np.clip(np.nan_to_num(new), 0, 1), crop)
        return out

    # ------------------------------------------------------------------ xử lý một khuôn mặt
    def _retouch(self, crop: np.ndarray, pts: np.ndarray, fw: float, p: dict) -> np.ndarray:
        hw = crop.shape[:2]
        lab = rgb_to_lab(crop)
        L, a, b = lab[..., 0].copy(), lab[..., 1].copy(), lab[..., 2].copy()
        skin = face_skin_mask(hw, pts, fw, lab)
        core = cv2.erode(skin, np.ones((3, 3), np.uint8)) if skin.max() > 0 else skin
        s_fine = max(0.7, 0.0045 * fw)                # thang lỗ chân lông
        base = cv2.GaussianBlur(L, (0, 0), s_fine)
        fine = L - base                               # texture gốc, luôn được giữ lại
        local = cv2.GaussianBlur(base, (0, 0), max(1.5, 0.03 * fw))

        # 1) mụn / đốm: điểm tối hơn hoặc đỏ hơn nền cục bộ, kích thước nhỏ
        if p["blemish"] > 0:
            k = p["blemish"] / 100.0
            a_loc = cv2.GaussianBlur(a, (0, 0), max(1.5, 0.03 * fw))
            score = (local - base) + 0.6 * np.maximum(a - a_loc, 0)
            thr = 7.0 - 4.5 * k
            cand = ((score > thr) & (core > 0.6)).astype(np.uint8)
            n, lbl, stats, _ = cv2.connectedComponentsWithStats(cand, connectivity=8)
            max_area = np.pi * (0.035 * fw) ** 2
            keep = np.zeros(n, bool)
            keep[1:] = stats[1:, cv2.CC_STAT_AREA] <= max_area
            spots = F.dilate(keep[lbl].astype(np.float32), max(1, 0.012 * fw))
            # nền để chữa = trung bình cục bộ KHÔNG tính chính các đốm (normalized convolution)
            sg = max(1.5, 0.03 * fw)
            valid = (1 - spots) * (skin > 0.3)
            den = cv2.GaussianBlur(valid, (0, 0), sg) + 1e-4
            loc = [cv2.GaussianBlur(ch * valid, (0, 0), sg) / den for ch in (base, a, b)]
            spots = F.feather(spots, max(0.8, 0.006 * fw)) * skin
            heal_L = loc[0] + fine * 0.4
            L = L + (heal_L - L) * spots
            a = a + (loc[1] - a) * spots
            b = b + (loc[2] - b) * spots
            base = cv2.GaussianBlur(L, (0, 0), s_fine)
            fine = L - base

        # 2) làm mịn tần số giữa (loang lổ, nếp nhỏ) bằng guided filter giữ cạnh; texture mịn cộng lại sau
        if p["smooth"] > 0 or p["texture"] != 0:
            k = p["smooth"] / 100.0
            # hai thang: nếp nhỏ (~4% mặt) và loang lổ lớn (~9% mặt)
            smooth_base = 0.5 * (_guided(base, base, 0.04 * fw, 30.0) + _guided(base, base, 0.09 * fw, 30.0)) \
                if k > 0 else base
            new_base = base + (smooth_base - base) * k
            tex = 1.0 + p["texture"] / 100.0
            L = L + ((new_base + fine * tex) - L) * skin

        # 3) đều màu da: làm mịn a*/b* (vết đỏ, loang màu) theo hướng dẫn của độ sáng
        if p["even_tone"] > 0:
            k = p["even_tone"] / 100.0
            a_s = _guided(base, a, 0.05 * fw, 25.0)
            b_s = _guided(base, b, 0.05 * fw, 25.0)
            a = a + (a_s - a) * skin * k
            b = b + (b_s - b) * skin * k

        sk = skin > 0.5
        ref = (float(np.median(L[sk])), float(np.median(a[sk])), float(np.median(b[sk]))) if sk.sum() > 50 else None

        # 4) quầng thâm: nâng vùng dưới mắt về độ sáng/màu của má
        if p["dark_circles"] > 0 and ref is not None:
            k = p["dark_circles"] / 100.0
            ue = under_eye_mask(hw, pts, fw)
            cheek = np.zeros(hw, np.uint8)
            for i in (F.CHEEK_R, F.CHEEK_L):
                cv2.circle(cheek, tuple(int(v) for v in pts[i].round()), max(2, int(0.06 * fw)), 1, -1)
            cheek = cheek.astype(bool) & sk
            cL = float(np.median(L[cheek])) if cheek.sum() > 20 else ref[0]
            ca = float(np.median(a[cheek])) if cheek.sum() > 20 else ref[1]
            cb = float(np.median(b[cheek])) if cheek.sum() > 20 else ref[2]
            lb = cv2.GaussianBlur(L, (0, 0), max(1.0, 0.02 * fw))
            lift = np.clip(cL - lb, 0, 14)
            L = L + lift * ue * k
            a = a + (ca - a) * ue * k * 0.5
            b = b + (cb - b) * ue * k * 0.5

        # 5) bóng dầu: vùng sáng ít màu nổi trên da -> nén về độ sáng da, trả lại sắc da
        if p["shine"] > 0 and ref is not None:
            k = p["shine"] / 100.0
            lb = cv2.GaussianBlur(L, (0, 0), max(1.0, 0.01 * fw))
            p70, p97 = np.percentile(lb[sk], [70, 97])
            chroma = np.hypot(a, b)
            shine = smoothstep(p70, max(p97, p70 + 1), lb) * (1 - smoothstep(12, 24, chroma)) * skin
            L = L - (lb - p70) * np.clip(shine, 0, 1) * 0.75 * k
            a = a + (ref[1] - a) * shine * 0.6 * k
            b = b + (ref[2] - b) * shine * 0.6 * k

        # 6) sáng da (giới hạn +6 L*, không đẩy quá L* 92 để tránh làm trắng bệch)
        if p["brightness"] != 0:
            d = p["brightness"] / 50.0 * 6.0
            L = L + d * skin * (1 - smoothstep(86.0, 94.0, L) if d > 0 else 1)

        out = np.clip(np.nan_to_num(lab_to_rgb(np.dstack([np.clip(L, 0, 100), a, b]).astype(np.float32))), 0, 1)
        # chỉ thay pixel thuộc vùng da / dưới mắt; phần còn lại giữ nguyên tuyệt đối (không qua đổi màu Lab)
        touched = F.dilate(np.maximum(skin, under_eye_mask(hw, pts, fw) if p["dark_circles"] > 0 else 0), 2) > 1e-3
        return np.where(touched[..., None], out, crop)

    def describe(self, p, state):
        faces = state["faces"] if isinstance(state, dict) else state
        n = len(faces) if faces else 0
        lines = super().describe(p, faces)
        return [lines[0] + f" · {n} khuôn mặt"] if lines else []
