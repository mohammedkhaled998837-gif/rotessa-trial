"""Reminders sent on an invoice already paid, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.reminder_after_settlement import ReminderAfterSettlementReport


def reminder_after_settlement_text(report: ReminderAfterSettlementReport) -> str:
    """By the day the reminder went out."""
    body = listing(
        report.rows,
        "No reminder goes out on an invoice the funder has settled.",
        ["Sent", "Invoice", "Funder", "Total", "Received"],
        lambda row: [
            row.sent_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.received_cents),
        ],
    )
    return (
        f"{body}\n  {report.reminders} reminders across {report.funders} funders chased invoices "
        f"worth {money(report.amount_cents)} that were already paid"
    )


def reminder_after_settlement_csv(report: ReminderAfterSettlementReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reminder_id", "number", "funder_reference", "sent_on", "total_cents", "received_cents"],
        [
            [
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                str(row.total_cents),
                str(row.received_cents),
            ]
            for row in report.rows
        ],
    )
