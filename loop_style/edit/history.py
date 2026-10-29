"""Lịch sử chỉnh sửa Undo/Redo theo snapshot tham số (không lưu ảnh -> tốn rất ít bộ nhớ)."""
from __future__ import annotations

import copy
import time


class History:
    def __init__(self, initial: dict, limit: int = 100, coalesce_seconds: float = 1.5):
        self.limit = limit
        self.coalesce_seconds = coalesce_seconds
        self._undo: list[tuple[str, dict, float]] = [("Mở ảnh", copy.deepcopy(initial), 0.0)]
        self._redo: list[tuple[str, dict, float]] = []

    @property
    def current(self) -> dict:
        return copy.deepcopy(self._undo[-1][1])

    def push(self, label: str, snapshot: dict) -> None:
        if snapshot == self._undo[-1][1]:
            return
        now = time.monotonic()
        last_label, _, last_t = self._undo[-1]
        # kéo cùng một thanh trượt liên tục -> gộp thành một bước
        if len(self._undo) > 1 and label == last_label and now - last_t < self.coalesce_seconds:
            self._undo[-1] = (label, copy.deepcopy(snapshot), now)
        else:
            self._undo.append((label, copy.deepcopy(snapshot), now))
            if len(self._undo) > self.limit + 1:
                del self._undo[1]   # giữ trạng thái gốc ở vị trí 0
        self._redo.clear()

    def can_undo(self) -> bool:
        return len(self._undo) > 1

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> dict | None:
        if not self.can_undo():
            return None
        self._redo.append(self._undo.pop())
        return self.current

    def redo(self) -> dict | None:
        if not self._redo:
            return None
        self._undo.append(self._redo.pop())
        return self.current

    def labels(self) -> list[str]:
        return [lbl for lbl, _, _ in self._undo]

    def __len__(self):
        return len(self._undo)
