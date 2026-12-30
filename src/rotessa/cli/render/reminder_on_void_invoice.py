"""Reminders sent about a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.reminder_on_void_invoice import ReminderOnVoidInvoiceReport


def reminder_on_void_invoice_text(report: ReminderOnVoidInvoiceReport) -> str:
    """By the day the reminder went out."""
    body = listing(
        report.rows,
        "No reminder goes out about a void invoice.",
        ["Sent", "Invoice", "Funder", "Total"],
        lambda row: [
            row.sent_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.total_cents),
        ],
    )
    return (
        f"{body}\n  {report.reminders} reminders across {report.funders} funders chased an invoice "
        "that was voided"
    )


def reminder_on_void_invoice_csv(report: ReminderOnVoidInvoiceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reminder_id", "number", "funder_reference", "sent_on", "total_cents"],
        [
            [
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                str(row.total_cents),
            ]
            for row in report.rows
        ],
    )
