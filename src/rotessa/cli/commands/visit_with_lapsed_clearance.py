"""The handler for the visits on lapsed clearances."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_with_lapsed_clearance as view_render
from rotessa.domain import visit_with_lapsed_clearance as clearance_rules

register = common.window_table(
    "visit-with-lapsed-clearance",
    "which delivered visits ran on a clearance that had expired",
    clearance_rules.visit_with_lapsed_clearance,
    view_render.visit_with_lapsed_clearance_table,
)
