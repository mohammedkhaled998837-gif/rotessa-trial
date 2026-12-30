"""Instalments due before their invoice was issued."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.instalment_due_before_issue import InstalmentDueBeforeIssueReport


def instalment_due_before_issue_text(report: InstalmentDueBeforeIssueReport) -> str:
    """By the day the instalment falls due."""
    body = listing(
        report.rows,
        "Every instalment falls due on or after the day its invoice was issued.",
        ["Due", "Invoice", "Funder", "Part", "Amount", "Issued", "Days early"],
        lambda row: [
            row.due_on.isoformat(),
            row.number,
            row.funder_reference,
            str(row.sequence),
            money(row.amount_cents),
            row.issued_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.instalments} instalments worth {money(report.amount_cents)} fall due "
        "before their invoice was issued"
    )


def instalment_due_before_issue_csv(report: InstalmentDueBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "instalment_id",
            "number",
            "funder_reference",
            "sequence",
            "amount_cents",
            "due_on",
            "issued_on",
        ],
        [
            [
                row.instalment_id,
                row.number,
                row.funder_reference,
                str(row.sequence),
                str(row.amount_cents),
                row.due_on.isoformat(),
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
