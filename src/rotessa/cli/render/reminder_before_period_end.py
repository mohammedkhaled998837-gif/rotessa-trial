"""Reminders sent before the period they bill had ended."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.reminder_before_period_end import ReminderBeforePeriodEndReport


def reminder_before_period_end_table(report: ReminderBeforePeriodEndReport) -> ReportTable:
    """By the day the reminder went out."""
    return ReportTable(
        fields=["reminder_id", "number", "funder_reference", "sent_on", "period_end", "days_early"],
        rows=[
            (
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                row.period_end.isoformat(),
                row.days_early,
            )
            for row in report.rows
        ],
        headings=["Sent", "Invoice", "Funder", "Period ends", "Days early"],
        empty="Every reminder goes out after the period it bills has ended.",
        total=(
            f"{report.reminders} reminders across {report.funders} funders went out before "
            "the period they bill had ended"
        ),
        display_rows=[
            [
                row.sent_on.isoformat(),
                row.number,
                row.funder_reference,
                row.period_end.isoformat(),
                str(row.days_early),
            ]
            for row in report.rows
        ],
    )
