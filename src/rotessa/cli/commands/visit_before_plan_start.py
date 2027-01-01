"""The handler for visits dated before the plan began."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_before_plan_start as view_render
from rotessa.domain import visit_before_plan_start as plan_rules

register = common.window_table(
    "visit-before-plan-start",
    "which visits are dated before the client's plan began",
    plan_rules.visit_before_plan_start,
    view_render.visit_before_plan_start_table,
)
