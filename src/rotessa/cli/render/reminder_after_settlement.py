"""Reminders sent on an invoice already paid, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.reminder_after_settlement import ReminderAfterSettlementReport


def reminder_after_settlement_table(report: ReminderAfterSettlementReport) -> ReportTable:
    """By the day the reminder went out."""
    return ReportTable(
        fields=[
            "reminder_id",
            "number",
            "funder_reference",
            "sent_on",
            "total_cents",
            "received_cents",
        ],
        rows=[
            (
                row.reminder_id,
                row.number,
                row.funder_reference,
                row.sent_on.isoformat(),
                row.total_cents,
                row.received_cents,
            )
            for row in report.rows
        ],
        headings=["Sent", "Invoice", "Funder", "Total", "Received"],
        empty="No reminder goes out on an invoice the funder has settled.",
        total=(
            f"{report.reminders} reminders across {report.funders} funders chased invoices "
            f"worth {money(report.amount_cents)} that were already paid"
        ),
        display_rows=[
            [
                row.sent_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.received_cents),
            ]
            for row in report.rows
        ],
    )
