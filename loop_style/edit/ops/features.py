"""Ngũ quan (chỉ đổi màu/độ sáng, không biến dạng): sáng lòng trắng mắt, chi tiết mống mắt, trắng răng, màu môi.
AI: Face Landmarker định vị; xử lý: mặt nạ theo landmark + điều chỉnh Lab có giới hạn."""
from __future__ import annotations

import cv2
import numpy as np

from ...regions import lab_to_rgb, rgb_to_lab, smoothstep
from ...vision import face as F
from .base import Operation, OpError, Param


class FeaturesOp(Operation):
    key = "features"
    label = "Mắt · Răng · Môi"
    PARAMS = (
        Param("eye_white", "Sáng lòng trắng mắt", 0.0, 0.0, 100.0, section="Mắt"),
        Param("iris", "Chi tiết mống mắt", 0.0, 0.0, 100.0, section="Mắt"),
        Param("teeth", "Trắng răng", 0.0, 0.0, 100.0, section="Răng"),
        Param("lips", "Độ đậm môi", 0.0, -100.0, 100.0, section="Môi"),
        Param("faces", "Áp dụng cho", "all", kind="choice", choices=("all", "largest"), section="Khuôn mặt",
              analysis=True),
    )

    def is_identity(self, p):
        return all(p[k] == 0 for k in ("eye_white", "iris", "teeth", "lips"))

    def analyze(self, rgb, p, ctx):
        if not F.available():
            raise OpError("Thiếu mô hình Face Landmarker – không chỉnh mắt/răng/môi được.")
        faces = F.detect_cached(rgb, ctx)
        if not faces:
            raise OpError("Không tìm thấy khuôn mặt đủ lớn.")
        return faces[:1] if p["faces"] == "largest" else faces

    def apply(self, rgb, p, faces):
        out = np.array(rgb, dtype=np.float32, copy=True)
        h, w = rgb.shape[:2]
        for face in faces:
            x0, y0, x1, y1 = face.bbox_px(w, h, pad=0.1)
            if x1 - x0 < 8 or y1 - y0 < 8:
                continue
            pts = face.px(w, h) - np.array([x0, y0], np.float32)
            out[y0:y1, x0:x1] = self._one(out[y0:y1, x0:x1], pts, face.width_px(w, h), p)
        return out

    def _one(self, crop, pts, fw, p):
        hw = crop.shape[:2]
        lab = rgb_to_lab(crop)
        L, a, b = lab[..., 0].copy(), lab[..., 1].copy(), lab[..., 2].copy()
        chroma = np.hypot(a, b)
        touched = np.zeros(hw, np.float32)
        if p["eye_white"] or p["iris"]:
            for eye, ring, c in ((F.RIGHT_EYE, F.RIGHT_IRIS, F.RIGHT_IRIS_C), (F.LEFT_EYE, F.LEFT_IRIS, F.LEFT_IRIS_C)):
                em = cv2.erode(F.poly_mask(hw, pts, eye), np.ones((3, 3), np.uint8))
                if em.sum() < 10:
                    continue
                center = pts[c]
                rad = float(np.mean(np.linalg.norm(pts[ring] - center, axis=1)))
                iris = np.zeros(hw, np.uint8)
                cv2.circle(iris, tuple(int(v) for v in center.round()), max(1, int(rad)), 1, -1, lineType=cv2.LINE_AA)
                iris = iris.astype(np.float32) * em
                if p["eye_white"]:
                    k = p["eye_white"] / 100.0
                    med = float(np.median(L[em > 0.5]))
                    sclera = em * (1 - F.dilate(iris, 1)) * smoothstep(med - 5, med + 8, L) \
                        * (1 - smoothstep(14.0, 26.0, chroma))
                    sclera = F.feather(sclera, max(0.6, 0.004 * fw))
                    L = L + np.minimum(6.0 * k, np.maximum(0, 92 - L)) * sclera
                    a = a * (1 - 0.6 * k * sclera)          # bớt gân đỏ
                    b = b * (1 - 0.5 * k * sclera)          # bớt ngả vàng
                    touched = np.maximum(touched, sclera)
                if p["iris"]:
                    k = p["iris"] / 100.0
                    im = F.feather(iris, max(0.5, 0.003 * fw))
                    blur = cv2.GaussianBlur(L, (0, 0), max(0.8, rad * 0.25))
                    L = L + (L - blur) * 0.8 * k * im + 3.0 * k * im
                    touched = np.maximum(touched, im)
        if p["teeth"]:
            k = p["teeth"] / 100.0
            mouth = cv2.erode(F.poly_mask(hw, pts, F.LIPS_INNER), np.ones((3, 3), np.uint8))
            if mouth.sum() > 20:
                med = float(np.median(L[mouth > 0.5]))
                teeth = mouth * smoothstep(med - 4, med + 6, L) * (1 - smoothstep(22.0, 34.0, chroma))
                teeth = F.feather(teeth, max(0.6, 0.004 * fw))
                b = b - np.maximum(b, 0) * 0.7 * k * teeth   # bỏ ngả vàng, không làm răng xanh
                L = L + np.minimum(5.0 * k, np.maximum(0, 92 - L)) * teeth
                touched = np.maximum(touched, teeth)
        if p["lips"]:
            k = p["lips"] / 100.0
            lips = F.poly_mask(hw, pts, F.LIPS_OUTER) * (1 - F.dilate(F.poly_mask(hw, pts, F.LIPS_INNER), 1))
            lips = F.feather(lips, max(0.8, 0.006 * fw))
            f = 1 + 0.45 * k * lips
            a, b = a * f, b * f
            touched = np.maximum(touched, lips)
        out = np.clip(np.nan_to_num(lab_to_rgb(np.dstack([np.clip(L, 0, 100), a, b]).astype(np.float32))), 0, 1)
        return np.where((touched > 1e-3)[..., None], out, crop)
