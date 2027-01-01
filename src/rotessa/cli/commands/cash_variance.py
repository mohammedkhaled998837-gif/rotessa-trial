"""The handler for what should have arrived against what did."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import cash_variance as view_render
from rotessa.domain import cash_variance as variance_rules

register = common.window_table(
    "cash-variance",
    "what arrived against what was still owed",
    variance_rules.cash_variance,
    view_render.cash_variance_table,
)
