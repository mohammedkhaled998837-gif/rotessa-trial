"""Issued invoices with nothing on them, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_no_lines import InvoiceNoLines


def invoice_no_lines_text(report: InvoiceNoLines) -> str:
    """The largest claim first."""
    body = listing(
        report.rows,
        "Every issued invoice says what it is for.",
        ["Invoice", "Funder", "Issued", "Total"],
        lambda row: [
            row.number,
            row.funder_reference,
            "" if row.issued_on is None else row.issued_on.isoformat(),
            money(row.total_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} issued invoices carry no lines, "
        f"{money(report.total_cents)} claimed"
    )


def invoice_no_lines_csv(report: InvoiceNoLines) -> str:
    """The same rows as a file."""
    return csv_text(
        ["number", "funder_reference", "issued_on", "total_cents"],
        [
            [
                row.number,
                row.funder_reference,
                "" if row.issued_on is None else row.issued_on.isoformat(),
                str(row.total_cents),
            ]
            for row in report.rows
        ],
    )
