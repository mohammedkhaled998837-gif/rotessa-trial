"""The handler for which clients incidents happen to."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import incident_clients as view_render
from rotessa.domain import incident_clients as client_rules

register = common.window_table(
    "incident-clients",
    "which clients incidents happen to",
    client_rules.incident_clients,
    view_render.incident_clients_table,
)
