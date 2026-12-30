"""Repeated payments, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_duplicate import PaymentDuplicate


def payment_duplicate_text(report: PaymentDuplicate) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No invoice took the same money twice on one day.",
        ["Invoice", "Funder", "Received", "Amount", "Times"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.received_on.isoformat(),
            money(row.amount_cents),
            str(row.payments),
        ],
    )
    return (
        f"{body}\n  {report.groups} invoice-days took the same money more than once, "
        f"{report.extra_payments} payments more than there should be, "
        f"{money(report.amount_cents)} of it"
    )


def payment_duplicate_csv(report: PaymentDuplicate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["invoice_reference", "funder_reference", "received_on", "amount", "payments"],
        [
            [
                row.invoice_reference,
                row.funder_reference,
                row.received_on.isoformat(),
                f"{row.amount_cents / 100:.2f}",
                str(row.payments),
            ]
            for row in report.rows
        ],
    )
