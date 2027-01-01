"""The handler for how long carers wait to be paid."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import pay_lag as view_render
from rotessa.domain import pay_lag as lag_rules

register = common.window_table(
    "pay-lag",
    "how long a carer waits to be paid",
    lag_rules.pay_lag,
    view_render.pay_lag_table,
)
