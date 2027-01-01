"""The handler for how concentrated the wage bill is."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import pay_concentration as view_render
from rotessa.domain import pay_concentration as pay_rules

register = common.window_table(
    "pay-concentration",
    "how much of the wage bill one carer carries",
    pay_rules.pay_concentration,
    view_render.pay_concentration_table,
)
