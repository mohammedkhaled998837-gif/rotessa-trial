"""Payments received after the balance was written off."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_after_write_off import PaymentAfterWriteOffReport


def payment_after_write_off_text(report: PaymentAfterWriteOffReport) -> str:
    """By the day the money came in."""
    body = listing(
        report.rows,
        "No money arrives after a balance has been written off.",
        ["Received", "Invoice", "Funder", "Amount", "Written off", "Days later"],
        lambda row: [
            row.received_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.written_off_on.isoformat(),
            str(row.days_late),
        ],
    )
    return (
        f"{body}\n  {report.payments} payments worth {money(report.amount_cents)} arrived after "
        "the balance had been written off"
    )


def payment_after_write_off_csv(report: PaymentAfterWriteOffReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "payment_id",
            "number",
            "funder_reference",
            "amount_cents",
            "received_on",
            "written_off_on",
            "days_late",
        ],
        [
            [
                row.payment_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.received_on.isoformat(),
                row.written_off_on.isoformat(),
                str(row.days_late),
            ]
            for row in report.rows
        ],
    )
