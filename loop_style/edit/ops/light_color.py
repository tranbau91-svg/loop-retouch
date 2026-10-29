"""Ánh sáng & màu thủ công: exposure, cân bằng trắng, contrast, highlights/shadows (cục bộ), whites/blacks,
vibrance/saturation và HSL 8 dải màu. Toàn bộ là biến đổi màu truyền thống, không có AI."""
from __future__ import annotations

import cv2
import numpy as np

from ...regions import lab_to_rgb, rgb_to_lab, smoothstep
from .base import Operation, Param, apply_rows, linear_to_srgb, srgb_to_linear

HSL_BANDS = (("red", "Đỏ", 30.0), ("orange", "Cam", 62.0), ("yellow", "Vàng", 95.0), ("green", "Lục", 140.0),
             ("aqua", "Ngọc", 200.0), ("blue", "Lam", 265.0), ("purple", "Tím", 305.0), ("magenta", "Hồng", 345.0))


def _hsl_params():
    out = []
    for key, name, _ in HSL_BANDS:
        out += [Param(f"hsl_{key}_h", f"{name} – sắc", section="HSL"),
                Param(f"hsl_{key}_s", f"{name} – bão hoà", section="HSL"),
                Param(f"hsl_{key}_l", f"{name} – độ sáng", section="HSL")]
    return tuple(out)


def _lookup(v: np.ndarray, table: np.ndarray) -> np.ndarray:
    """Tra bảng 1025 điểm trên L* 0..100 có nội suy tuyến tính (nhanh hơn np.interp ~4 lần)."""
    x = np.clip(v, 0.0, 100.0) * np.float32((len(table) - 1) / 100.0)
    i = np.minimum(x.astype(np.int32), len(table) - 2)
    f = x - i
    return table[i] * (1 - f) + table[i + 1] * f


class LightColorOp(Operation):
    key = "light"
    label = "Ánh sáng & màu"
    PARAMS = (
        Param("exposure", "Phơi sáng (EV)", 0.0, -3.0, 3.0, 0.05, section="Ánh sáng"),
        Param("contrast", "Tương phản", section="Ánh sáng"),
        Param("highlights", "Vùng sáng", section="Ánh sáng"),
        Param("shadows", "Vùng tối", section="Ánh sáng"),
        Param("whites", "Điểm trắng", section="Ánh sáng"),
        Param("blacks", "Điểm đen", section="Ánh sáng"),
        Param("temperature", "Nhiệt độ màu", section="Màu"),
        Param("tint", "Tint (lục ↔ hồng)", section="Màu"),
        Param("vibrance", "Vibrance", section="Màu"),
        Param("saturation", "Bão hoà", section="Màu"),
    ) + _hsl_params()

    # ------------------------------------------------------------------ đường cong
    @staticmethod
    def global_curve(p: dict) -> tuple[np.ndarray, np.ndarray]:
        """Đường cong L* toàn cục (contrast, whites, blacks), luôn đơn điệu tăng."""
        x = np.linspace(0, 100, 1025, dtype=np.float32)
        u = x / 100.0
        c, wh, bl = p["contrast"] / 100.0, p["whites"] / 100.0, p["blacks"] / 100.0
        y = x - c * 10.0 * np.sin(2 * np.pi * u)
        y = y + wh * 12.0 * smoothstep(0.55, 0.97, u) * np.clip((1.0 - u) * 8 + 0.15, 0, 1)
        y = y + bl * 12.0 * (1 - smoothstep(0.03, 0.4, u)) * np.clip(u * 8 + 0.15, 0, 1)
        y = np.maximum.accumulate(np.clip(y, 0, 100))
        return x, y.astype(np.float32)

    @staticmethod
    def local_delta(p: dict) -> tuple[np.ndarray, np.ndarray]:
        """Độ dịch L* theo độ sáng nền cục bộ (highlights / shadows) – giữ chi tiết như tone mapping."""
        x = np.linspace(0, 100, 1025, dtype=np.float32)
        u = x / 100.0
        w_h = smoothstep(0.45, 0.82, u) * np.clip((1.02 - u) / 0.22, 0, 1)
        w_s = (1 - smoothstep(0.18, 0.55, u)) * np.clip((u + 0.02) / 0.2, 0, 1)
        d = p["highlights"] / 100.0 * 20.0 * w_h + p["shadows"] / 100.0 * 22.0 * w_s
        return x, d.astype(np.float32)

    # ------------------------------------------------------------------ áp dụng
    def _linear_stage(self, rgb: np.ndarray, p: dict) -> np.ndarray:
        ev, t, ti = p["exposure"], p["temperature"] / 100.0, p["tint"] / 100.0
        if ev == 0 and t == 0 and ti == 0:
            return rgb
        lin = srgb_to_linear(rgb)
        gains = np.array([2 ** (0.30 * t), 2 ** (-0.22 * ti), 2 ** (-0.30 * t)], np.float32)
        gains /= float(gains @ np.array([0.2126, 0.7152, 0.0722], np.float32))   # giữ độ sáng
        gains = gains * np.float32(2 ** ev)
        lin = lin * gains
        m = float(gains.max())
        if m > 1.0:
            # vai mềm: giá trị m (trắng gốc sau khi nhân) về đúng 1, đạo hàm liên tục tại k -> không cắt cứng
            k = 0.8
            q = 1.0 / (1.0 - k) - 1.0 / (m - k)
            lin = np.where(lin > k, k + (lin - k) / (1.0 + (lin - k) * q), lin)
        return linear_to_srgb(lin)

    def apply(self, rgb: np.ndarray, p: dict, state=None) -> np.ndarray:
        h, w = rgb.shape[:2]
        gx, gy = self.global_curve(p)
        need_global = p["contrast"] or p["whites"] or p["blacks"]
        need_local = p["highlights"] or p["shadows"]
        hsl = [(c, p[f"hsl_{k}_h"] / 100.0, p[f"hsl_{k}_s"] / 100.0, p[f"hsl_{k}_l"] / 100.0) for k, _, c in HSL_BANDS]
        hsl = [b for b in hsl if b[1] or b[2] or b[3]]
        vib, sat = p["vibrance"] / 100.0, p["saturation"] / 100.0
        base = None
        # ảnh nhỏ (preview): đổi sang Lab một lần; ảnh lớn: theo dải để giới hạn RAM
        lab_full = rgb_to_lab(self._linear_stage(rgb, p)) if h * w <= 4_000_000 else None
        if need_local:
            # nền độ sáng cục bộ trên toàn ảnh (σ theo kích thước ảnh -> preview & export như nhau)
            if lab_full is not None:
                L = lab_full[..., 0]
            else:
                L = np.empty((h, w), np.float32)
                for y in range(0, h, 768):
                    sl = slice(y, min(h, y + 768))
                    L[sl] = rgb_to_lab(self._linear_stage(rgb[sl], p))[..., 0]
            base = cv2.GaussianBlur(L, (0, 0), max(2.0, max(h, w) * 0.012))
            del L
            lx, ld = self.local_delta(p)

        def fn(chunk, sl):
            lab = lab_full[sl] if lab_full is not None else rgb_to_lab(self._linear_stage(chunk, p))
            L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
            if need_global:
                L = _lookup(L, gy)
            if base is not None:
                L = L + _lookup(base[sl], ld)
            if hsl or vib or sat:
                C = np.hypot(a, b)
                H = np.degrees(np.arctan2(b, a)) % 360.0
                ramp = smoothstep(3.0, 14.0, C)
                if hsl:
                    dh = np.zeros_like(C)
                    ds = np.zeros_like(C)
                    dl = np.zeros_like(C)
                    ws = []
                    for center, *_ in hsl:
                        d = (H - center + 180.0) % 360.0 - 180.0
                        ws.append(np.exp(-0.5 * (d / 24.0) ** 2))
                    norm = np.maximum(1.0, sum(ws))
                    for wgt, (_, bh, bs, bl) in zip(ws, hsl):
                        wn = wgt / norm * ramp
                        dh += wn * bh * 30.0
                        ds += wn * bs
                        dl += wn * bl * 15.0
                    H = H + dh
                    C = C * np.clip(1.0 + ds, 0.0, 2.0)
                    L = L + dl
                if vib:
                    skin = smoothstep(15, 30, H) * (1 - smoothstep(65, 80, H)) * smoothstep(25, 40, L)
                    f = vib * (1 - smoothstep(25.0, 70.0, C)) * (1 - 0.6 * skin)
                    C = C * np.clip(1.0 + f, 0.0, 2.0)
                if sat:
                    C = C * max(0.0, 1.0 + sat)
                rad = np.radians(H)
                a, b = C * np.cos(rad), C * np.sin(rad)
            out = lab_to_rgb(np.dstack([np.clip(L, 0, 100), a, b]).astype(np.float32))
            return np.clip(np.nan_to_num(out), 0, 1)

        return apply_rows(fn, rgb)
