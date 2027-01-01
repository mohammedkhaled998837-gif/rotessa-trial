"""The handler for how much of the delivered care each contract carries."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import funder_hours_share as view_render
from rotessa.domain import funder_hours_share as share_rules

register = common.window_table(
    "funder-hours-share",
    "how much of the rota each contract carries",
    share_rules.funder_hours_share,
    view_render.funder_hours_share_table,
)
