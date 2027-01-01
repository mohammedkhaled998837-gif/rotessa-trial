"""The handler for completed visits with no delivered minutes."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_completed_no_minutes as view_render
from rotessa.domain import visit_completed_no_minutes as completed_rules

register = common.window_table(
    "visit-completed-no-minutes",
    "which completed visits record no delivered minutes",
    completed_rules.visit_completed_no_minutes,
    view_render.visit_completed_no_minutes_table,
)
