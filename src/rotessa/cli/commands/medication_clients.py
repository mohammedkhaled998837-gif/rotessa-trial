"""The handler for how much medicine each client is on."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import medication_clients as view_render
from rotessa.domain import medication_clients as client_rules

register = common.window_table(
    "medication-clients",
    "how much medicine each client is on",
    client_rules.medication_clients,
    view_render.medication_clients_table,
)
