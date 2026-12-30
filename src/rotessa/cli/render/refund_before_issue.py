"""Refunds that went back before their invoice was issued."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_before_issue import RefundBeforeIssueReport


def refund_before_issue_text(report: RefundBeforeIssueReport) -> str:
    """By the day the money went back."""
    body = listing(
        report.rows,
        "Every refund goes back on or after the day its invoice was issued.",
        ["Refunded", "Invoice", "Funder", "Amount", "Issued", "Days early"],
        lambda row: [
            row.refunded_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.issued_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.refunds} refunds worth {money(report.amount_cents)} went back before "
        "the invoice they belong to was issued"
    )


def refund_before_issue_csv(report: RefundBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["refund_id", "number", "funder_reference", "amount_cents", "refunded_on", "issued_on"],
        [
            [
                row.refund_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.refunded_on.isoformat(),
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
