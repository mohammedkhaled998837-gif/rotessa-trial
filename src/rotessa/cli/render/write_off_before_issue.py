"""Write-offs recorded before their invoice was issued."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_before_issue import WriteOffBeforeIssueReport


def write_off_before_issue_text(report: WriteOffBeforeIssueReport) -> str:
    """By the day the loss was booked."""
    body = listing(
        report.rows,
        "Every write-off is recorded on or after the day its invoice was issued.",
        ["Written off", "Invoice", "Funder", "Amount", "Issued", "Days early"],
        lambda row: [
            row.written_off_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.issued_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.write_offs} write-offs worth {money(report.amount_cents)} were "
        "recorded before the invoice they belong to was issued"
    )


def write_off_before_issue_csv(report: WriteOffBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "write_off_id",
            "number",
            "funder_reference",
            "amount_cents",
            "written_off_on",
            "issued_on",
        ],
        [
            [
                row.write_off_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.written_off_on.isoformat(),
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
