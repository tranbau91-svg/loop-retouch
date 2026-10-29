"""Bọc StyleTransferEngine (AI Style Learning) thành một thao tác trong phiên chỉnh sửa."""
from __future__ import annotations

from ...describe import plan_lines
from ...engine import StyleTransferEngine
from ...profile import GROUPS, merge_settings
from .base import Operation, OpError, Param


class StyleOp(Operation):
    key = "style"
    label = "Phong cách đã học"
    PARAMS = (
        Param("profile_id", "Hồ sơ phong cách", "", kind="profile", section="Phong cách", analysis=True),
        Param("strength", "Cường độ phong cách", 80.0, 0.0, 100.0, section="Phong cách"),
    ) + tuple(Param(f"g_{k}", v, True, kind="bool", section="Nhóm phong cách") for k, v in GROUPS.items())

    def __init__(self):
        self.engine = StyleTransferEngine()

    def is_identity(self, p):
        return not p["profile_id"] or p["strength"] <= 0 or not any(p[f"g_{k}"] for k in GROUPS)

    def analysis_key(self, p):
        return (("profile_id", p["profile_id"]),)

    def analyze(self, rgb, p, ctx):
        if ctx.library is None:
            raise OpError("Chưa có thư viện hồ sơ phong cách.")
        try:
            profile = ctx.library.get(p["profile_id"])
        except Exception as e:
            raise OpError(f"Không mở được hồ sơ phong cách: {e}") from e
        prep = self.engine.prepare(rgb)
        plan = self.engine.plan(prep, profile, merge_settings(profile.settings))
        return prep, plan, profile.updated_at

    def apply(self, rgb, p, state):
        prep, plan, _ = state
        groups = {k: bool(p[f"g_{k}"]) for k in GROUPS}
        return self.engine.render(rgb, plan, prep, p["strength"] / 100.0, groups)

    def describe(self, p, state):
        if state is None:
            return []
        return [f"Phong cách “{state[1].profile_name}” {p['strength']:.0f}%"] + ["  " + s for s in plan_lines(state[1])]
