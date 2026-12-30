"""Refunds that went back before the invoice was paid."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_before_payment import RefundBeforePaymentReport


def refund_before_payment_text(report: RefundBeforePaymentReport) -> str:
    """By the day the refund went back."""
    body = listing(
        report.rows,
        "Every refund goes back after the invoice has taken money.",
        ["Refunded", "Invoice", "Funder", "Amount", "First paid", "Days early"],
        lambda row: [
            row.refunded_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.first_paid_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.refunds} refunds worth {money(report.amount_cents)} went back before "
        "the invoice took any money"
    )


def refund_before_payment_csv(report: RefundBeforePaymentReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["refund_id", "number", "funder_reference", "amount_cents", "refunded_on", "first_paid_on"],
        [
            [
                row.refund_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.refunded_on.isoformat(),
                row.first_paid_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
