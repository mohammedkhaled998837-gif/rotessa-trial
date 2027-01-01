"""The handler for the visits with no plan line."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_no_plan as view_render
from rotessa.domain import visit_no_plan as unplanned_rules

register = common.window_table(
    "visit-no-plan",
    "which visits have no plan line behind them",
    unplanned_rules.visit_no_plan,
    view_render.visit_no_plan_table,
)
