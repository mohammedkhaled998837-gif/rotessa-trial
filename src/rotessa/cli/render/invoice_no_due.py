"""Invoices with no due date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_no_due import InvoiceNoDue


def invoice_no_due_text(report: InvoiceNoDue) -> str:
    """The largest still owed first."""
    body = listing(
        report.rows,
        "Every invoice names a day to pay it by.",
        ["Invoice", "Funder", "Issued", "Total", "Still owed"],
        lambda row: [
            row.number,
            row.funder_reference,
            "" if row.issued_on is None else row.issued_on.isoformat(),
            money(row.total_cents),
            money(row.outstanding_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices carry no due date, "
        f"{money(report.outstanding_cents)} owed on them"
    )


def invoice_no_due_csv(report: InvoiceNoDue) -> str:
    """The same rows as a file."""
    return csv_text(
        ["number", "funder_reference", "issued_on", "total_cents", "outstanding_cents"],
        [
            [
                row.number,
                row.funder_reference,
                "" if row.issued_on is None else row.issued_on.isoformat(),
                str(row.total_cents),
                str(row.outstanding_cents),
            ]
            for row in report.rows
        ],
    )
