"""Làm phẳng nếp nhăn vải: trang phục (váy cưới, áo dài, vest) và phông nền studio.

Mặt nạ: Selfie Multiclass (AI) – lớp quần áo / nền. Xử lý (truyền thống): nếp nhăn là bóng đổ mềm ở dải tần trung
(~0,3–3% kích thước ảnh). Dải này được tách bằng hiệu hai Gauss và giảm đi, trừ nơi có cạnh sắc (đường may, viền,
mép váy) và vải có hoa văn (ren, thêu – hoa văn cùng thang với nếp nhăn nên được giữ nguyên); mảng sáng tối lớn
(ánh sáng chung) giữ nguyên. Nền chỉ được làm phẳng ở vùng phẳng/ít chi tiết (phông) – cây cối, bàn ghế
nhiều chi tiết gần như không bị đụng tới.
"""
from __future__ import annotations

import cv2
import numpy as np

from ...regions import lab_to_rgb, rgb_to_lab, smoothstep
from ...vision import body as B
from .base import Operation, OpError, Param


class FabricOp(Operation):
    key = "fabric"
    label = "Vải & phông nền"
    PARAMS = (
        Param("clothes", "Làm phẳng nếp nhăn trang phục", 0.0, 0.0, 100.0, section="Nếp nhăn"),
        Param("backdrop", "Làm phẳng nếp nhăn phông nền", 0.0, 0.0, 100.0, section="Nếp nhăn"),
    )

    def is_identity(self, p):
        return p["clothes"] == 0 and p["backdrop"] == 0

    def analyze(self, rgb, p, ctx):
        if not B.seg_available():
            raise OpError("Thiếu mô hình Selfie Multiclass – không tách được trang phục / nền.")
        seg = B.segment_cached(rgb, ctx)
        if seg is None:
            raise OpError("Không phân vùng được ảnh.")
        return {k: seg[k] for k in ("clothes", "background")}

    def apply(self, rgb, p, seg):
        h, w = rgb.shape[:2]
        side = max(h, w)

        def up(m):
            return cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)

        lab = rgb_to_lab(rgb)
        L = lab[..., 0]
        s_a, s_b = max(0.8, 0.003 * side), max(4.0, 0.03 * side)
        g_a = cv2.GaussianBlur(L, (0, 0), s_a)
        band = g_a - cv2.GaussianBlur(L, (0, 0), s_b)         # nếp nhăn; < s_a (ren) và > s_b (ánh sáng) không đụng
        gx, gy = cv2.Sobel(g_a, cv2.CV_32F, 1, 0), cv2.Sobel(g_a, cv2.CV_32F, 0, 1)
        edge = np.hypot(gx, gy) / 8.0 * s_a                   # chênh L* qua một bước s_a – cạnh sắc thì lớn
        soft = 1 - smoothstep(6.0, 14.0, cv2.GaussianBlur(edge, (0, 0), s_a))
        # vải có hoa văn (ren, thêu, kim sa): năng lượng chi tiết mịn cao -> hoa văn cùng thang với nếp nhăn,
        # không tách được -> giữ nguyên; chỉ làm phẳng vải trơn (satin, lụa, voan, phông)
        texture = cv2.GaussianBlur(np.abs(L - g_a), (0, 0), s_b / 3)
        soft *= 1 - smoothstep(0.8, 2.0, texture)
        weight = np.zeros((h, w), np.float32)
        if p["clothes"]:
            weight += up(seg["clothes"]) * (p["clothes"] / 100.0)
        if p["backdrop"]:
            # chỉ vùng ít chi tiết: năng lượng gradient cục bộ thấp
            g = cv2.GaussianBlur(np.abs(cv2.Laplacian(g_a, cv2.CV_32F)), (0, 0), 0.01 * side)
            calm = 1 - smoothstep(0.6, 2.0, g)
            weight += up(seg["background"]) * calm * (p["backdrop"] / 100.0)
        weight = np.clip(cv2.GaussianBlur(weight, (0, 0), max(1.0, 0.002 * side)), 0, 1)
        # tối đa 75%: giữ lại một phần nếp gấp để vải vẫn có khối (100% làm vải trông phẳng như giấy)
        newL = L - band * soft * weight * 0.75
        out = lab_to_rgb(np.dstack([np.clip(newL, 0, 100), lab[..., 1], lab[..., 2]]).astype(np.float32))
        return np.where((weight > 1e-3)[..., None], np.clip(np.nan_to_num(out), 0, 1), rgb).astype(np.float32)
