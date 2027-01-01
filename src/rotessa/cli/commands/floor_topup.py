"""The handler for what a week under the floor is worth."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import floor_topup as view_render
from rotessa.domain import floor_topup as topup_rules

register = common.window_table(
    "floor-topup",
    "what the weeks that came in under a contract's floor are worth",
    topup_rules.floor_topup,
    view_render.floor_topup_table,
)
