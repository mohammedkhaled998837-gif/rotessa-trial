"""Credits issued before the invoice they reduce."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_before_issue import CreditBeforeIssueReport


def credit_before_issue_text(report: CreditBeforeIssueReport) -> str:
    """By the day the credit was issued."""
    body = listing(
        report.rows,
        "Every credit is issued on or after the day its invoice was.",
        ["Issued", "Invoice", "Funder", "Amount", "Invoice issued", "Days early"],
        lambda row: [
            row.issued_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.invoice_issued_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.credits} credits worth {money(report.amount_cents)} were issued before "
        "the invoice they reduce"
    )


def credit_before_issue_csv(report: CreditBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "credit_id",
            "number",
            "funder_reference",
            "amount_cents",
            "issued_on",
            "invoice_issued_on",
        ],
        [
            [
                row.credit_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.issued_on.isoformat(),
                row.invoice_issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
