"""The handler for how much of the delivered care each carer did."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import carer_hours_share as view_render
from rotessa.domain import carer_hours_share as share_rules

register = common.window_table(
    "carer-hours-share",
    "how much of the delivered care each carer did",
    share_rules.carer_hours_share,
    view_render.carer_hours_share_table,
)
