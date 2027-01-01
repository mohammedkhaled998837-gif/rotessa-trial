"""The handler for which clients the complaints are about."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import complaint_clients as view_render
from rotessa.domain import complaint_clients as client_rules

register = common.window_table(
    "complaint-clients",
    "which clients the complaints are about",
    client_rules.complaint_clients,
    view_render.complaint_clients_table,
)
