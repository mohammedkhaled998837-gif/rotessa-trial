"""The handler for reminders sent on an invoice already paid."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import reminder_after_settlement as view_render
from rotessa.domain import reminder_after_settlement as reminder_rules

register = common.window_table(
    "reminder-after-settlement",
    "which reminders chased an invoice the funder had already paid",
    reminder_rules.reminder_after_settlement,
    view_render.reminder_after_settlement_table,
)
