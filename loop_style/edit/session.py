"""EditSession: phiên chỉnh sửa non-destructive cho một ảnh.

- Ảnh gốc (LoadedImage.rgb) được khoá chỉ-đọc; mọi thao tác tạo mảng mới.
- Preview chạy trên proxy (cạnh dài ≤ preview_side) và cache kết quả từng bước: đổi tham số bước k chỉ tính lại
  từ k trở đi; phân tích (landmark, mặt nạ…) chỉ chạy lại khi đầu vào hoặc tham số phân tích đổi.
- Export dùng lại state đã phân tích trên proxy (toạ độ chuẩn hoá) và chạy ở độ phân giải gốc.
- Tham số + lịch sử là dữ liệu nhỏ; phiên được lưu thành JSON (sidecar) để mở lại.
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Callable

import numpy as np

from ..config import app_dir
from ..image_io import LoadedImage, file_fingerprint, resize_max, save_image
from .history import History
from .ops.base import OpContext, OpError, Operation

log = logging.getLogger(__name__)
SIDECAR_VERSION = 1


class SessionCancelled(Exception):
    pass


def _sig(*parts) -> str:
    return hashlib.sha1(repr(parts).encode()).hexdigest()[:16]


class EditSession:
    def __init__(self, li: LoadedImage, ops: list[Operation], ctx: OpContext | None = None,
                 preview_side: int = 1800, params: dict | None = None):
        self.source = li
        li.rgb.flags.writeable = False            # bảo vệ ảnh gốc khỏi mọi thao tác ghi tại chỗ
        self.ops = list(ops)
        self.ctx = ctx or OpContext()
        self.proxy = resize_max(li.rgb, preview_side)
        if self.proxy is not li.rgb:
            self.proxy.flags.writeable = False
        self.params: dict[str, dict] = {op.key: op.defaults() for op in self.ops}
        if params:
            self.set_all(params, record=False)
        self.history = History(self.params)
        self._stages: dict[str, dict] = {}
        self.errors: dict[str, str] = {}
        self._fingerprint: str | None = None

    # ------------------------------------------------------------------ tham số
    def op(self, key: str) -> Operation:
        for o in self.ops:
            if o.key == key:
                return o
        raise KeyError(key)

    def get(self, key: str) -> dict:
        return copy.deepcopy(self.params[key])

    def set(self, key: str, values: dict, label: str | None = None, record: bool = True) -> None:
        merged = {**self.params[key], **values}
        self.params[key] = self.op(key).validate(merged)
        if record:
            self.history.push(label or f"{self.op(key).label}", self.params)

    def set_all(self, params: dict, record: bool = True, label: str = "Áp thiết lập") -> None:
        for o in self.ops:
            if o.key in params:
                self.params[o.key] = o.validate(params[o.key])
        if record:
            self.history.push(label, self.params)

    def reset(self) -> None:
        self.params = {op.key: op.defaults() for op in self.ops}
        self.history.push("Về ảnh gốc", self.params)

    def undo(self) -> bool:
        snap = self.history.undo()
        if snap is None:
            return False
        self.params = snap
        return True

    def redo(self) -> bool:
        snap = self.history.redo()
        if snap is None:
            return False
        self.params = snap
        return True

    def is_modified(self) -> bool:
        return any(not o.is_identity(self.params[o.key]) for o in self.ops)

    def invalidate(self, key: str | None = None) -> None:
        """Bỏ cache (ví dụ hồ sơ phong cách vừa được phân tích lại)."""
        if key is None:
            self._stages.clear()
        else:
            self._stages.pop(key, None)

    # ------------------------------------------------------------------ render
    def _run_preview(self, cancel: Callable[[], bool] | None = None) -> np.ndarray:
        img = self.proxy
        prev = "src"
        self.errors = {}
        for o in self.ops:
            if cancel and cancel():
                raise SessionCancelled()
            p = self.params[o.key]
            if o.is_identity(p):
                self._stages.pop(o.key, None)
                continue
            asig = _sig(prev, o.key, o.analysis_key(p))
            sig = _sig(prev, o.key, sorted(p.items()))
            st = self._stages.get(o.key)
            if st and st["sig"] == sig:
                img, prev = st["out"], sig
                continue
            try:
                state = st["state"] if st and st["asig"] == asig else o.analyze(img, p, self.ctx)
                out = o.apply(img, p, state)
            except OpError as e:
                self.errors[o.key] = str(e)
                self._stages.pop(o.key, None)
                continue
            except Exception as e:  # lỗi bất ngờ của một bước không được làm hỏng cả phiên
                log.exception("Bước %s lỗi", o.key)
                self.errors[o.key] = f"Lỗi xử lý: {e}"
                self._stages.pop(o.key, None)
                continue
            out = np.ascontiguousarray(out, dtype=np.float32)
            out.flags.writeable = False
            self._stages[o.key] = {"sig": sig, "asig": asig, "state": state, "out": out}
            img, prev = out, sig
        return img

    def render_preview(self, cancel: Callable[[], bool] | None = None) -> np.ndarray:
        return self._run_preview(cancel)

    def render_full(self, progress: Callable[[int, int, str], None] | None = None,
                    cancel: Callable[[], bool] | None = None) -> np.ndarray:
        self._run_preview(cancel)        # bảo đảm state phân tích khớp tham số hiện tại
        active = [o for o in self.ops if o.key in self._stages]
        img = self.source.rgb
        for i, o in enumerate(active):
            if cancel and cancel():
                raise SessionCancelled()
            if progress:
                progress(i, len(active), o.label)
            out = o.apply(img, self.params[o.key], self._stages[o.key]["state"])
            if img is not self.source.rgb:
                del img
            img = out
        if progress:
            progress(len(active), len(active), "")
        return img if img is not self.source.rgb else np.array(img)

    def export(self, out_path: str | Path, quality: int = 95, overwrite: bool = False, strip_gps: bool = False,
               progress=None, cancel=None) -> Path:
        img = self.render_full(progress, cancel)
        try:
            return save_image(img, out_path, source=self.source, quality=quality, overwrite=overwrite,
                              strip_gps=strip_gps)
        finally:
            del img

    def describe(self) -> list[str]:
        lines = []
        for o in self.ops:
            st = self._stages.get(o.key)
            if st is not None:
                lines += o.describe(self.params[o.key], st["state"])
        lines += [f"⚠ {self.op(k).label}: {v}" for k, v in self.errors.items()]
        return lines

    def close(self) -> None:
        self._stages.clear()
        self.proxy = None

    # ------------------------------------------------------------------ sidecar
    @property
    def fingerprint(self) -> str:
        if self._fingerprint is None:
            self._fingerprint = file_fingerprint(self.source.path)
        return self._fingerprint

    @staticmethod
    def sidecar_dir() -> Path:
        return app_dir() / "sessions"

    def sidecar_path(self) -> Path:
        return self.sidecar_dir() / f"{self.fingerprint}.json"

    def to_json(self) -> dict:
        return {"version": SIDECAR_VERSION, "source": os.path.abspath(self.source.path),
                "fingerprint": self.fingerprint, "params": self.params}

    def save_sidecar(self, path: str | Path | None = None) -> Path:
        p = Path(path) if path else self.sidecar_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
        return p

    @classmethod
    def load_sidecar_params(cls, li_path: str | Path, path: str | Path | None = None) -> dict | None:
        """Tham số phiên chỉnh đã lưu cho ảnh này (khớp theo dấu vân tay nội dung), hoặc None."""
        try:
            p = Path(path) if path else cls.sidecar_dir() / f"{file_fingerprint(li_path)}.json"
            if not p.is_file():
                return None
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("version") != SIDECAR_VERSION:
                return None
            return d.get("params")
        except (OSError, ValueError):
            return None
