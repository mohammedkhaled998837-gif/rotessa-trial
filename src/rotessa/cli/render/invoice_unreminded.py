"""Invoices that fell due unchased, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_unreminded import InvoiceUnreminded


def invoice_unreminded_text(report: InvoiceUnreminded) -> str:
    """The oldest due date first."""
    body = listing(
        report.rows,
        "Every invoice that fell due was chased.",
        ["Invoice", "Funder", "Due", "Days late", "Due now"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.due_on.isoformat(),
            str(row.days_late),
            money(row.due_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices were never chased, "
        f"{money(report.due_cents)} still due"
    )


def invoice_unreminded_csv(report: InvoiceUnreminded) -> str:
    """The same rows as a file."""
    return csv_text(
        ["number", "funder_reference", "due_on", "days_late", "due_cents"],
        [
            [
                row.number,
                row.funder_reference,
                row.due_on.isoformat(),
                str(row.days_late),
                str(row.due_cents),
            ]
            for row in report.rows
        ],
    )
