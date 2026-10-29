"""API chung cho mọi thao tác chỉnh sửa (non-destructive).

Một Operation là hàm thuần: apply(ảnh_vào, tham_số, state) -> ảnh_ra, KHÔNG sửa mảng đầu vào.
- PARAMS mô tả tham số (giao diện tự dựng thanh trượt từ đây, validate tự kẹp biên).
- analyze() chạy trên ảnh xem trước (proxy) để tìm landmark / mặt nạ / trường biến dạng. State phải độc lập độ phân
  giải (toạ độ chuẩn hoá 0..1, mặt nạ nhỏ được phóng to khi apply) để preview và export cho cùng kết quả.
- is_identity(): tham số mặc định -> pipeline bỏ qua, trả nguyên mảng.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

import numpy as np


class OpError(Exception):
    """Lỗi có thể hiển thị cho người dùng (ví dụ: không tìm thấy khuôn mặt, file LUT hỏng)."""


@dataclass(frozen=True)
class Param:
    name: str
    label: str
    default: Any = 0.0
    lo: float = -100.0
    hi: float = 100.0
    step: float = 1.0
    kind: str = "slider"          # slider | bool | choice | file | profile | hidden
    section: str = ""
    choices: tuple = ()
    tip: str = ""
    analysis: bool = False        # True: đổi tham số này phải phân tích lại (vd. chọn người, file LUT)


@dataclass
class OpContext:
    """Tài nguyên dùng chung cho các thao tác trong một phiên (thư viện hồ sơ, cache mô hình…)."""
    library: Any = None
    shared: dict = field(default_factory=dict)


class Operation:
    key = ""
    label = ""
    geometric = False
    PARAMS: tuple[Param, ...] = ()

    def defaults(self) -> dict:
        return {p.name: copy.deepcopy(p.default) for p in self.PARAMS}

    def validate(self, values: dict | None) -> dict:
        out = self.defaults()
        for p in self.PARAMS:
            if values is None or p.name not in values:
                continue
            v = values[p.name]
            if p.kind == "slider":
                try:
                    v = float(v)
                except (TypeError, ValueError) as e:
                    raise OpError(f"{self.label}: '{p.label}' phải là số") from e
                if not np.isfinite(v):
                    raise OpError(f"{self.label}: '{p.label}' không hợp lệ")
                v = float(min(p.hi, max(p.lo, v)))
            elif p.kind == "bool":
                v = bool(v)
            elif p.kind == "choice":
                if v not in p.choices:
                    raise OpError(f"{self.label}: giá trị '{v}' không hợp lệ cho '{p.label}'")
            elif p.kind in ("file", "profile"):
                v = "" if v is None else str(v)
            out[p.name] = v
        return out

    def is_identity(self, params: dict) -> bool:
        d = self.defaults()
        return all(params.get(k) == v for k, v in d.items())

    def analysis_key(self, params: dict) -> tuple:
        return tuple((p.name, repr(params.get(p.name))) for p in self.PARAMS if p.analysis)

    def analyze(self, rgb: np.ndarray, params: dict, ctx: OpContext) -> Any:
        return None

    def apply(self, rgb: np.ndarray, params: dict, state: Any) -> np.ndarray:
        raise NotImplementedError

    def describe(self, params: dict, state: Any) -> list[str]:
        """Dòng mô tả những gì thao tác thực sự làm (hiện trên giao diện)."""
        changed = [f"{p.label} {params[p.name]:+g}" for p in self.PARAMS
                   if p.kind == "slider" and params[p.name] != p.default]
        return [f"{self.label}: " + ", ".join(changed)] if changed else []


def apply_rows(fn, rgb: np.ndarray, rows: int = 768, extra: dict | None = None) -> np.ndarray:
    """Chạy hàm điểm-ảnh fn(chunk, sl) theo dải ngang để giới hạn bộ nhớ tạm với ảnh lớn."""
    out = np.empty_like(rgb, dtype=np.float32)
    h = rgb.shape[0]
    if h * rgb.shape[1] <= 4_000_000:
        out[:] = fn(rgb, slice(0, h))
        return out
    for y in range(0, h, rows):
        sl = slice(y, min(h, y + rows))
        out[sl] = fn(rgb[sl], sl)
    return out


# --------------------------------------------------------------------------- không gian màu
def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)
