"""The handler for the incidents recorded after a client left."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_after_client_left as view_render
from rotessa.domain import incident_after_client_left as left_rules

register = common.window_table(
    "incident-after-client-left",
    "which incidents belong to a client whose care has ended",
    left_rules.incident_after_client_left,
    view_render.incident_after_client_left_table,
)
