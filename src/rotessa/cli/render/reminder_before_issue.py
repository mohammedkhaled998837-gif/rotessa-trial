"""Reminders sent before the invoice existed."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.reminder_before_issue import ReminderBeforeIssueReport


def reminder_before_issue_text(report: ReminderBeforeIssueReport) -> str:
    """By the day the reminder went out."""
    body = listing(
        report.rows,
        "Every reminder goes out after its invoice was issued.",
        ["Sent", "Invoice", "Funder", "Issued", "Days early"],
        lambda row: [
            row.sent_on.isoformat(),
            row.number,
            row.funder_reference,
            row.issued_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.reminders} reminders across {report.funders} funders were sent before "
        "the invoice they chase was issued"
    )


def reminder_before_issue_csv(report: ReminderBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reminder_id", "number", "funder_reference", "sent_on", "issued_on", "days_early"],
        [
            [
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                row.issued_on.isoformat(),
                str(row.days_early),
            ]
            for row in report.rows
        ],
    )
