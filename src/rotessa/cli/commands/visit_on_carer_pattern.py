"""The handler for the visits booked on a carer's never-work day."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import visit_on_carer_pattern as view_render
from rotessa.domain import visit_on_carer_pattern as pattern_rules

register = common.window_table(
    "visit-on-carer-pattern",
    "which visits are booked on a day their carer never works",
    pattern_rules.visit_on_carer_pattern,
    view_render.visit_on_carer_pattern_table,
)
