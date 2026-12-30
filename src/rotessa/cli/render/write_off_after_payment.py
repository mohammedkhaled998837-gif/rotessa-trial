"""Write-offs booked on an invoice already paid in full."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_after_payment import WriteOffAfterPaymentReport


def write_off_after_payment_text(report: WriteOffAfterPaymentReport) -> str:
    """By the day the loss was booked."""
    body = listing(
        report.rows,
        "Nothing is written off on an invoice the funder has already paid.",
        ["Written off", "Invoice", "Funder", "Amount", "Total", "Received"],
        lambda row: [
            row.written_off_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            money(row.total_cents),
            money(row.received_cents),
        ],
    )
    return (
        f"{body}\n  {report.write_offs} write-offs worth {money(report.amount_cents)} were booked "
        "on invoices that were already paid in full"
    )


def write_off_after_payment_csv(report: WriteOffAfterPaymentReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "write_off_id",
            "number",
            "funder_reference",
            "amount_cents",
            "written_off_on",
            "total_cents",
            "received_cents",
        ],
        [
            [
                row.write_off_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.written_off_on.isoformat(),
                str(row.total_cents),
                str(row.received_cents),
            ]
            for row in report.rows
        ],
    )
