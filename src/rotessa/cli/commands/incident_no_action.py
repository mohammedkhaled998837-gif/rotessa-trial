"""The handler for the incidents with nothing promised."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_no_action as view_render
from rotessa.domain import incident_no_action as bare_rules

register = common.window_table(
    "incident-no-action",
    "which incidents carry no action at all",
    bare_rules.incident_no_action,
    view_render.incident_no_action_table,
)
