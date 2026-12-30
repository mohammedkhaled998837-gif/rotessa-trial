"""Invoices due before they were issued, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_due_before_issued import InvoiceDueBeforeIssuedReport


def invoice_due_before_issued_text(report: InvoiceDueBeforeIssuedReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every invoice falls due after it was issued.",
        ["Invoice", "Funder", "Issued", "Due", "Days backwards", "Claimed"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.issued_on.isoformat(),
            row.due_on.isoformat(),
            str(row.days_backwards),
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices worth {money(report.amount_cents)} fell due "
        "before they were issued"
    )


def invoice_due_before_issued_csv(report: InvoiceDueBeforeIssuedReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_reference",
            "funder_reference",
            "issued_on",
            "due_on",
            "days_backwards",
            "claimed",
        ],
        [
            [
                row.invoice_reference,
                row.funder_reference,
                row.issued_on.isoformat(),
                row.due_on.isoformat(),
                str(row.days_backwards),
                f"{row.amount_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
