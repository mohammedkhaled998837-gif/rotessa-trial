"""The handler for invoices credited past their total."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import credit_over_total as view_render
from rotessa.domain import credit_over_total as credit_rules

register = common.window_table(
    "credit-over-total",
    "which invoices were credited for more than they ask for",
    credit_rules.credit_over_total,
    view_render.credit_over_total_table,
)
