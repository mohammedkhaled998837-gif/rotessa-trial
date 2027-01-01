"""The handler for the incidents closed before they happened."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_closed_early as view_render
from rotessa.domain import incident_closed_early as closure_rules

register = common.window_table(
    "incident-closed-early",
    "which incidents were closed before the day they happened",
    closure_rules.incident_closed_early,
    view_render.incident_closed_early_table,
)
