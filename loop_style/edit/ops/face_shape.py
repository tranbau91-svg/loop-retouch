"""Chỉnh dáng khuôn mặt (liquify): thon mặt, cằm, mắt to, thu gọn cánh mũi.

THAO TÁC HÌNH HỌC – mặc định tắt (mọi tham số = 0) và ghi rõ trong lịch sử. Biên độ bị giới hạn theo bề rộng mặt và
kiểm tra chống gập ảnh. Vị trí lấy từ landmark (AI: Face Landmarker); biến dạng là remap truyền thống.
"""
from __future__ import annotations

import numpy as np

from ...vision import face as F
from ...vision.warp import Field, Radial, Translate, apply_field, make_safe
from .base import Operation, OpError, Param

LIMITS = {"slim": 0.045, "chin": 0.035, "eyes": 0.10, "nose": 0.18}   # biên độ tối đa (tỉ lệ bề rộng mặt / hệ số)


def face_field(face: F.Face, w: int, h: int, p: dict) -> Field:
    pts = face.px(w, h)
    fw = face.width_px(w, h)
    W = float(w)
    ks = []
    center_x = float(pts[F.NOSE_TIP][0])
    slim = p["slim"] / 100.0
    if slim:
        # đường hàm hai bên kéo vào trong; mạnh nhất ở góc hàm, giảm dần lên tai và xuống cằm
        for side in (F.JAW_R, F.JAW_L):
            n = len(side)
            for i, idx in enumerate(side):
                prof = np.sin(np.pi * (i + 0.5) / n) ** 0.7
                P = pts[idx]
                dirx = np.sign(center_x - P[0])
                v = (dirx * slim * LIMITS["slim"] * fw * prof / W, 0.0)
                ks.append(Translate((P[0] / W, P[1] / W), v, 0.09 * fw / W))
    chin = p["chin"] / 100.0
    if chin:
        P = pts[F.CHIN]
        ks.append(Translate((P[0] / W, P[1] / W), (0.0, chin * LIMITS["chin"] * fw / W), 0.10 * fw / W))
    eyes = p["eyes"] / 100.0
    if eyes:
        for eye, c in ((F.RIGHT_EYE, F.RIGHT_IRIS_C), (F.LEFT_EYE, F.LEFT_IRIS_C)):
            ew = float(np.ptp(pts[eye][:, 0]))
            C = pts[eye].mean(0)
            ks.append(Radial((C[0] / W, C[1] / W), 1.05 * ew / W, eyes * LIMITS["eyes"]))
    nose = p["nose"] / 100.0
    if nose:
        r, l = pts[F.NOSE_WING_R], pts[F.NOSE_WING_L]
        half = abs(l[0] - r[0]) / 2
        for P in (r, l):
            dirx = np.sign(center_x - P[0])
            ks.append(Translate((P[0] / W, P[1] / W), (dirx * nose * LIMITS["nose"] * half / W, 0.0), 0.06 * fw / W))
    x0, y0, x1, y1 = face.bbox_px(w, h, pad=0.45)
    f = Field(ks, roi=(x0 / w, y0 / h, x1 / w, y1 / h))
    return make_safe(f, w, h)


class FaceShapeOp(Operation):
    key = "face_shape"
    label = "Dáng khuôn mặt"
    geometric = True
    PARAMS = (
        Param("slim", "Thon mặt", 0.0, 0.0, 100.0, section="Dáng mặt (biến dạng – dùng nhẹ tay)"),
        Param("chin", "Cằm (− ngắn, + dài)", 0.0, -100.0, 100.0, section="Dáng mặt (biến dạng – dùng nhẹ tay)"),
        Param("eyes", "Mắt to", 0.0, 0.0, 100.0, section="Dáng mặt (biến dạng – dùng nhẹ tay)"),
        Param("nose", "Thu gọn cánh mũi", 0.0, 0.0, 100.0, section="Dáng mặt (biến dạng – dùng nhẹ tay)"),
        Param("faces", "Áp dụng cho", "largest", kind="choice", choices=("largest", "all"), section="Khuôn mặt",
              analysis=True),
    )

    def is_identity(self, p):
        return all(p[k] == 0 for k in ("slim", "chin", "eyes", "nose"))

    def analysis_key(self, p):
        return tuple(sorted(p.items()))   # trường biến dạng phụ thuộc mọi tham số

    def analyze(self, rgb, p, ctx):
        if not F.available():
            raise OpError("Thiếu mô hình Face Landmarker – không chỉnh dáng mặt được.")
        faces = F.detect_cached(rgb, ctx)
        if not faces:
            raise OpError("Không tìm thấy khuôn mặt đủ lớn.")
        faces = faces[:1] if p["faces"] == "largest" else faces
        h, w = rgb.shape[:2]
        fields = [face_field(f, w, h, p) for f in faces]
        return {"faces": faces, "scales": [f.scale for f in fields]}

    def apply(self, rgb, p, state):
        h, w = rgb.shape[:2]
        out = rgb
        for face, scale in zip(state["faces"], state["scales"]):
            f = face_field(face, w, h, p)
            f.scale = scale          # dùng đúng hệ số an toàn đã kiểm tra trên preview
            out = apply_field(out, f)
        return out if out is not rgb else np.array(rgb, dtype=np.float32)

    def describe(self, p, state):
        lines = super().describe(p, state)
        if lines and state and min(state["scales"]) < 1:
            lines.append("  ⚠ Đã tự giảm biên độ để tránh gập/méo ảnh.")
        return lines
