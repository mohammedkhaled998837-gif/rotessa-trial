"""Payments received before the period they settle began."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_before_period_start import PaymentBeforePeriodReport


def payment_before_period_start_text(report: PaymentBeforePeriodReport) -> str:
    """By the day the money came in."""
    body = listing(
        report.rows,
        "Every payment arrives after the period it settles has begun.",
        ["Received", "Invoice", "Funder", "Amount", "Period starts", "Days early"],
        lambda row: [
            row.received_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.period_start.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.payments} payments worth {money(report.amount_cents)} were received "
        "before the period they settle had begun"
    )


def payment_before_period_start_csv(report: PaymentBeforePeriodReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["payment_id", "number", "funder_reference", "amount_cents", "received_on", "period_start"],
        [
            [
                row.payment_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.received_on.isoformat(),
                row.period_start.isoformat(),
            ]
            for row in report.rows
        ],
    )
