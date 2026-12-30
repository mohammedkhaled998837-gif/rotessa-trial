"""Payments with no reference, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_no_reference import PaymentNoReference


def payment_no_reference_text(report: PaymentNoReference) -> str:
    """The payments, the earliest first."""
    body = listing(
        report.rows,
        "Every payment carries a reference.",
        ["Invoice", "Funder", "Received", "Amount", "Method"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.received_on.isoformat(),
            money(row.amount_cents),
            row.method,
        ],
    )
    return (
        f"{body}\n  {report.payments} payments worth {money(report.amount_cents)} "
        f"from {report.funders} funders carry no reference"
    )


def payment_no_reference_csv(report: PaymentNoReference) -> str:
    """The same rows as a file."""
    return csv_text(
        ["payment_id", "invoice_reference", "funder_reference", "received_on", "amount", "method"],
        [
            [
                row.payment_id,
                row.invoice_reference,
                row.funder_reference,
                row.received_on.isoformat(),
                f"{row.amount_cents / 100:.2f}",
                row.method,
            ]
            for row in report.rows
        ],
    )
