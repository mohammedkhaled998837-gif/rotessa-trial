"""The handler for reminders sent about a void invoice."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import reminder_on_void_invoice as view_render
from rotessa.domain import reminder_on_void_invoice as reminder_rules

register = common.window_table(
    "reminder-on-void-invoice",
    "which reminders chased an invoice that was voided",
    reminder_rules.reminder_on_void_invoice,
    view_render.reminder_on_void_invoice_table,
)
