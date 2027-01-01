"""The handler for the pay lines paid under the carer's rate."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import pay_under_rate as view_render
from rotessa.domain import pay_under_rate as short_rules

register = common.window_table(
    "pay-under-rate",
    "which pay lines paid a carer less than their own rate, and by how much",
    short_rules.pay_under_rate,
    view_render.pay_under_rate_table,
)
