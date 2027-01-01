"""The handler for the incidents with no summary."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_no_summary as view_render
from rotessa.domain import incident_no_summary as summary_rules

register = common.window_table(
    "incident-no-summary",
    "which incidents say nothing about what happened",
    summary_rules.incident_no_summary,
    view_render.incident_no_summary_table,
)
