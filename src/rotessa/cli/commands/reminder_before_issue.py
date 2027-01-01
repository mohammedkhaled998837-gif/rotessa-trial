"""The handler for reminders sent before the invoice existed."""

from __future__ import annotations

from rotessa.cli.commands import common
from rotessa.cli.render import reminder_before_issue as view_render
from rotessa.domain import reminder_before_issue as reminder_rules

register = common.window_table(
    "reminder-before-issue",
    "which reminders were sent before their invoice was issued",
    reminder_rules.reminder_before_issue,
    view_render.reminder_before_issue_table,
)
