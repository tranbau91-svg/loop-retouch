"""Pipeline chỉnh sửa non-destructive (Loop AI Retouch)."""
from __future__ import annotations

from .history import History
from .ops.base import OpContext, OpError, Operation, Param
from .session import EditSession, SessionCancelled


def default_ops() -> list[Operation]:
    """Danh sách thao tác theo đúng thứ tự áp dụng."""
    from .ops.body import BodyOp, LegsOp
    from .ops.cleanup import CleanupOp, HairOp
    from .ops.fabric import FabricOp
    from .ops.face_shape import FaceShapeOp
    from .ops.features import FeaturesOp
    from .ops.light_color import LightColorOp
    from .ops.lut import LutOp
    from .ops.skin import SkinOp
    from .ops.style import StyleOp
    return [BodyOp(), LegsOp(), FaceShapeOp(), CleanupOp(), SkinOp(), FeaturesOp(), HairOp(), FabricOp(),
            StyleOp(), LutOp(), LightColorOp()]


__all__ = ["EditSession", "History", "OpContext", "OpError", "Operation", "Param", "SessionCancelled", "default_ops"]
