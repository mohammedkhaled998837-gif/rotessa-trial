"""Money taken on withdrawn invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_on_void_invoice import PaymentOnVoid


def payment_on_void_invoice_text(report: PaymentOnVoid) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No money was taken against a withdrawn invoice.",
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
        f"{body}\n  {report.payments} payments worth {money(report.amount_cents)} from "
        f"{report.funders} funders were taken against invoices that were withdrawn"
    )


def payment_on_void_invoice_csv(report: PaymentOnVoid) -> str:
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
