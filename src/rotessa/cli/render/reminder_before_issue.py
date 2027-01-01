"""Reminders sent before the invoice existed."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.reminder_before_issue import ReminderBeforeIssueReport


def reminder_before_issue_table(report: ReminderBeforeIssueReport) -> ReportTable:
    """By the day the reminder went out."""
    return ReportTable(
        fields=["reminder_id", "number", "funder_reference", "sent_on", "issued_on", "days_early"],
        rows=[
            (
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                row.issued_on.isoformat(),
                row.days_early,
            )
            for row in report.rows
        ],
        headings=["Sent", "Invoice", "Funder", "Issued", "Days early"],
        empty="Every reminder goes out after its invoice was issued.",
        total=(
            f"{report.reminders} reminders across {report.funders} funders were sent before "
            "the invoice they chase was issued"
        ),
        display_rows=[
            [
                row.sent_on.isoformat(),
                row.number,
                row.funder_reference,
                row.issued_on.isoformat(),
                str(row.days_early),
            ]
            for row in report.rows
        ],
    )
