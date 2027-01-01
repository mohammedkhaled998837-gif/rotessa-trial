"""Reminders sent about a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.reminder_on_void_invoice import ReminderOnVoidInvoiceReport


def reminder_on_void_invoice_table(report: ReminderOnVoidInvoiceReport) -> ReportTable:
    """By the day the reminder went out."""
    return ReportTable(
        fields=["reminder_id", "number", "funder_reference", "sent_on", "total_cents"],
        rows=[
            (
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                row.total_cents,
            )
            for row in report.rows
        ],
        headings=["Sent", "Invoice", "Funder", "Total"],
        empty="No reminder goes out about a void invoice.",
        total=(
            f"{report.reminders} reminders across {report.funders} funders chased an invoice "
            "that was voided"
        ),
        display_rows=[
            [
                row.sent_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.total_cents),
            ]
            for row in report.rows
        ],
    )
