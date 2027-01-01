"""The handler for how much of the team's absence one carer accounts for."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import absence_share as view_render
from rotessa.domain import absence_share as share_rules

register = common.window_table(
    "absence-share",
    "how much of the team's absence one carer accounts for",
    share_rules.absence_share,
    view_render.absence_share_table,
)
