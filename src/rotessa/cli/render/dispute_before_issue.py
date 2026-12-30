"""Disputes raised before their invoice existed."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_before_issue import DisputeBeforeIssueReport


def dispute_before_issue_text(report: DisputeBeforeIssueReport) -> str:
    """By the day the dispute was opened."""
    body = listing(
        report.rows,
        "Every dispute is opened on or after the day its invoice was issued.",
        ["Opened", "Invoice", "Funder", "Amount", "Issued", "Days early"],
        lambda row: [
            row.opened_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.issued_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.disputes} disputes worth {money(report.amount_cents)} were opened "
        "before their invoice was issued"
    )


def dispute_before_issue_csv(report: DisputeBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["dispute_id", "number", "funder_reference", "amount_cents", "opened_on", "issued_on"],
        [
            [
                row.dispute_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.opened_on.isoformat(),
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
