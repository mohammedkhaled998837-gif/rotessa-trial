"""The handler for how long each client's care was suspended."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_pauses as view_render
from rotessa.domain import client_pauses as pause_rules

register = common.window_table(
    "client-pauses",
    "how long each client's care was suspended, and the visits it cancelled",
    pause_rules.client_pauses,
    view_render.client_pauses_table,
)
