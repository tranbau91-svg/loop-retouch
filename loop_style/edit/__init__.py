"""Pipeline chỉnh sửa non-destructive (Loop AI Retouch)."""
from __future__ import annotations

from .history import History
from .ops.base import OpContext, OpError, Operation, Param
from .session import EditSession, SessionCancelled


def default_ops() -> list[Operation]:
    """Danh sách thao tác theo đúng thứ tự áp dụng."""
    from .ops.light_color import LightColorOp
    from .ops.lut import LutOp
    from .ops.style import StyleOp
    return [StyleOp(), LutOp(), LightColorOp()]


__all__ = ["EditSession", "History", "OpContext", "OpError", "Operation", "Param", "SessionCancelled", "default_ops"]
