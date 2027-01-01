"""The handler for how much of the rota one client carries."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import client_hours_share as view_render
from rotessa.domain import client_hours_share as share_rules

register = common.window_table(
    "client-hours-share",
    "how much of the rota one client carries",
    share_rules.client_hours_share,
    view_render.client_hours_share_table,
)
