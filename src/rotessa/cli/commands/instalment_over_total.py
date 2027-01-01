"""The handler for invoices whose instalments add up to too much."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import instalment_over_total as view_render
from rotessa.domain import instalment_over_total as instalment_rules

register = common.window_table(
    "instalment-over-total",
    "which instalment schedules ask for more than their invoice",
    instalment_rules.instalment_over_total,
    view_render.instalment_over_total_table,
)
