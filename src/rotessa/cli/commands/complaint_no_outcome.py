"""The handler for the closed complaints with no outcome."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import complaint_no_outcome as view_render
from rotessa.domain import complaint_no_outcome as outcome_rules

register = common.window_table(
    "complaint-no-outcome",
    "which closed complaints say nothing about how they ended",
    outcome_rules.complaint_no_outcome,
    view_render.complaint_no_outcome_table,
)
