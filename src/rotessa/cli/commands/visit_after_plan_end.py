"""The handler for the visits dated after the plan ended."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_after_plan_end as view_render
from rotessa.domain import visit_after_plan_end as plan_rules

register = common.window_table(
    "visit-after-plan-end",
    "which visits are dated after the client's plan ended",
    plan_rules.visit_after_plan_end,
    view_render.visit_after_plan_end_table,
)
