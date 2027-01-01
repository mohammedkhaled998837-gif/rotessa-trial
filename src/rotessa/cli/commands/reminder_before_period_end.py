"""The handler for reminders sent before the period ended."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import reminder_before_period_end as view_render
from rotessa.domain import reminder_before_period_end as reminder_rules

register = common.window_table(
    "reminder-before-period-end",
    "which reminders were sent before the period they bill had ended",
    reminder_rules.reminder_before_period_end,
    view_render.reminder_before_period_end_table,
)
