"""Credits issued on an invoice already paid in full."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_after_payment import CreditAfterPaymentReport


def credit_after_payment_text(report: CreditAfterPaymentReport) -> str:
    """By the day the credit was issued."""
    body = listing(
        report.rows,
        "No credit is issued on an invoice the funder has already paid.",
        ["Issued", "Invoice", "Funder", "Amount", "Total", "Received"],
        lambda row: [
            row.issued_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            money(row.total_cents),
            money(row.received_cents),
        ],
    )
    return (
        f"{body}\n  {report.credits} credits worth {money(report.amount_cents)} were issued on "
        "invoices that were already paid in full"
    )


def credit_after_payment_csv(report: CreditAfterPaymentReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "credit_id",
            "number",
            "funder_reference",
            "amount_cents",
            "issued_on",
            "total_cents",
            "received_cents",
        ],
        [
            [
                row.credit_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.issued_on.isoformat(),
                str(row.total_cents),
                str(row.received_cents),
            ]
            for row in report.rows
        ],
    )
