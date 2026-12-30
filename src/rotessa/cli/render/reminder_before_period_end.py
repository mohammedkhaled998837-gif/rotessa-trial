"""Reminders sent before the period they bill had ended."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.reminder_before_period_end import ReminderBeforePeriodEndReport


def reminder_before_period_end_text(report: ReminderBeforePeriodEndReport) -> str:
    """By the day the reminder went out."""
    body = listing(
        report.rows,
        "Every reminder goes out after the period it bills has ended.",
        ["Sent", "Invoice", "Funder", "Period ends", "Days early"],
        lambda row: [
            row.sent_on.isoformat(),
            row.number,
            row.funder_reference,
            row.period_end.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.reminders} reminders across {report.funders} funders went out before "
        "the period they bill had ended"
    )


def reminder_before_period_end_csv(report: ReminderBeforePeriodEndReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reminder_id", "number", "funder_reference", "sent_on", "period_end", "days_early"],
        [
            [
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                row.period_end.isoformat(),
                str(row.days_early),
            ]
            for row in report.rows
        ],
    )
