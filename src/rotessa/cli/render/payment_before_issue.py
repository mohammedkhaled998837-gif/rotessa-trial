"""Money that arrived before the invoice, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_before_issue import PaymentBeforeIssueReport


def payment_before_issue_text(report: PaymentBeforeIssueReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No money arrived before the invoice it is against.",
        ["Invoice", "Funder", "Received", "Issued", "Days early", "Amount"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.received_on.isoformat(),
            row.issued_on.isoformat(),
            str(row.days_early),
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.payments} payments worth {money(report.amount_cents)} were received "
        "before their invoice was issued"
    )


def payment_before_issue_csv(report: PaymentBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "payment_id",
            "invoice_reference",
            "funder_reference",
            "received_on",
            "issued_on",
            "amount",
        ],
        [
            [
                row.payment_id,
                row.invoice_reference,
                row.funder_reference,
                row.received_on.isoformat(),
                row.issued_on.isoformat(),
                f"{row.amount_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
