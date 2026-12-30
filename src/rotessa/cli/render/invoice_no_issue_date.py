"""Invoices with no issue date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_no_issue_date import InvoiceNoIssueDate


def invoice_no_issue_date_text(report: InvoiceNoIssueDate) -> str:
    """The largest still owed first."""
    body = listing(
        report.rows,
        "Every invoice on the books says when it went out.",
        ["Invoice", "Funder", "State", "Total", "Still owed"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.state,
            money(row.total_cents),
            money(row.outstanding_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices carry no issue date, "
        f"{money(report.outstanding_cents)} owed on them"
    )


def invoice_no_issue_date_csv(report: InvoiceNoIssueDate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["number", "funder_reference", "state", "total_cents", "outstanding_cents"],
        [
            [
                row.number,
                row.funder_reference,
                row.state,
                str(row.total_cents),
                str(row.outstanding_cents),
            ]
            for row in report.rows
        ],
    )
