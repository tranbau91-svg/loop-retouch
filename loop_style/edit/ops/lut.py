"""LUT 3D định dạng .cube (Adobe/Resolve): đọc, kiểm tra và áp dụng bằng nội suy tam tuyến tính."""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np

from .base import Operation, OpError, Param, apply_rows


def parse_cube(path: str) -> np.ndarray:
    """Trả về mảng (N, N, N, 3) đánh chỉ số [r, g, b] trong không gian [0,1]."""
    size, dmin, dmax, rows = None, np.zeros(3), np.ones(3), []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                up = s.upper()
                if up.startswith("TITLE"):
                    continue
                if up.startswith("LUT_1D_SIZE"):
                    raise OpError("LUT 1D chưa được hỗ trợ, hãy dùng LUT 3D (.cube).")
                if up.startswith("LUT_3D_SIZE"):
                    size = int(s.split()[1])
                    continue
                if up.startswith("DOMAIN_MIN"):
                    dmin = np.array([float(v) for v in s.split()[1:4]])
                    continue
                if up.startswith("DOMAIN_MAX"):
                    dmax = np.array([float(v) for v in s.split()[1:4]])
                    continue
                parts = s.split()
                if len(parts) >= 3:
                    rows.append([float(v) for v in parts[:3]])
    except OpError:
        raise
    except (OSError, ValueError) as e:
        raise OpError(f"Không đọc được LUT: {e}") from e
    if not size or size < 2 or size > 129:
        raise OpError("File .cube thiếu hoặc sai LUT_3D_SIZE.")
    if len(rows) != size ** 3:
        raise OpError(f"LUT hỏng: cần {size ** 3} dòng màu, có {len(rows)}.")
    data = np.asarray(rows, np.float32)
    if not np.all(np.isfinite(data)):
        raise OpError("LUT chứa giá trị không hợp lệ.")
    if np.any(dmax <= dmin):
        raise OpError("DOMAIN_MIN/MAX không hợp lệ.")
    # .cube: R thay đổi nhanh nhất -> reshape theo [b, g, r] rồi đổi trục về [r, g, b]
    lut = data.reshape(size, size, size, 3).transpose(2, 1, 0, 3)
    return np.ascontiguousarray(lut), dmin.astype(np.float32), dmax.astype(np.float32)


@lru_cache(maxsize=8)
def _load_cached(path: str, mtime: float):
    return parse_cube(path)


def load_cube(path: str):
    if not path or not os.path.isfile(path):
        raise OpError(f"Không tìm thấy file LUT: {path}")
    return _load_cached(path, os.path.getmtime(path))


def apply_lut(rgb: np.ndarray, lut: np.ndarray, dmin=None, dmax=None) -> np.ndarray:
    n = lut.shape[0]
    x = rgb if dmin is None else (rgb - dmin) / (dmax - dmin)
    x = np.clip(x, 0.0, 1.0) * (n - 1)
    i0 = np.minimum(x.astype(np.int32), n - 2)
    f = x - i0
    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
    out = np.zeros(rgb.shape, np.float32)
    for dr in (0, 1):
        wr = fr if dr else 1 - fr
        for dg in (0, 1):
            wg = fg if dg else 1 - fg
            for db in (0, 1):
                wb = fb if db else 1 - fb
                out += lut[r0 + dr, g0 + dg, b0 + db] * (wr * wg * wb)
    return np.clip(out, 0.0, 1.0)


def identity_cube(n: int = 17) -> np.ndarray:
    g = np.linspace(0, 1, n, dtype=np.float32)
    r, gg, b = np.meshgrid(g, g, g, indexing="ij")
    return np.stack([r, gg, b], axis=-1)


def write_cube(path: str, lut: np.ndarray, title: str = "Loop") -> None:
    n = lut.shape[0]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f'TITLE "{title}"\nLUT_3D_SIZE {n}\n')
        for b in range(n):
            for g in range(n):
                for r in range(n):
                    v = lut[r, g, b]
                    fh.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")


class LutOp(Operation):
    key = "lut"
    label = "LUT màu (.cube)"
    PARAMS = (
        Param("path", "File LUT", "", kind="file", section="LUT", analysis=True),
        Param("strength", "Cường độ LUT", 100.0, 0.0, 100.0, section="LUT"),
    )

    def is_identity(self, p: dict) -> bool:
        return not p["path"] or p["strength"] <= 0

    def analyze(self, rgb, p, ctx):
        return load_cube(p["path"])

    def apply(self, rgb, p, state):
        lut, dmin, dmax = state
        s = np.float32(p["strength"] / 100.0)

        def fn(chunk, _sl):
            res = apply_lut(chunk, lut, dmin, dmax)
            return res if s >= 1 else chunk + (res - chunk) * s

        return apply_rows(fn, rgb)

    def describe(self, p, state):
        return [f"LUT: {os.path.basename(p['path'])} – {p['strength']:.0f}%"] if p["path"] else []
