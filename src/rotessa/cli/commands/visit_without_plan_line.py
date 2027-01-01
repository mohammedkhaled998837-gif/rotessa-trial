"""The handler for the visits no plan line asked for."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_without_plan_line as view_render
from rotessa.domain import visit_without_plan_line as line_rules

register = common.window_table(
    "visit-without-plan-line",
    "which visits to a planned client no plan line asked for",
    line_rules.visit_without_plan_line,
    view_render.visit_without_plan_line_table,
)
