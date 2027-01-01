"""The handler for the clients with nothing in the window."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_inactive as view_render
from rotessa.domain import client_inactive as inactive_rules

register = common.window_table(
    "client-inactive",
    "which clients on the books had no visit at all in the window",
    inactive_rules.client_inactive,
    view_render.client_inactive_table,
)
