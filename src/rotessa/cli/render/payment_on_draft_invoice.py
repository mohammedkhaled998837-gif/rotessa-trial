"""Payments received against a draft invoice."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_on_draft_invoice import PaymentOnDraftReport


def payment_on_draft_invoice_text(report: PaymentOnDraftReport) -> str:
    """By the day the money came in."""
    body = listing(
        report.rows,
        "No money is received against a draft invoice.",
        ["Received", "Invoice", "Funder", "Amount"],
        lambda row: [
            row.received_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.payments} payments worth {money(report.amount_cents)} across "
        f"{report.funders} funders were received against a draft"
    )


def payment_on_draft_invoice_csv(report: PaymentOnDraftReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["payment_id", "number", "funder_reference", "amount_cents", "received_on"],
        [
            [
                row.payment_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.received_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
