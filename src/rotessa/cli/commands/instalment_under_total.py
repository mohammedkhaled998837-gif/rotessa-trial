"""The handler for invoices whose instalments add up to too little."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import instalment_under_total as view_render
from rotessa.domain import instalment_under_total as instalment_rules

register = common.window_table(
    "instalment-under-total",
    "which instalment schedules leave a balance behind",
    instalment_rules.instalment_under_total,
    view_render.instalment_under_total_table,
)
