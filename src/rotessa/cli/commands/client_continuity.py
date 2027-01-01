"""The handler for how many carers a client's care arrives with."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_continuity as view_render
from rotessa.domain import client_continuity as continuity_rules

register = common.window_table(
    "client-continuity",
    "how many carers each client's delivered care came from",
    continuity_rules.client_continuity,
    view_render.client_continuity_table,
)
