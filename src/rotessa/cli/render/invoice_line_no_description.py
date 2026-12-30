"""Invoice lines with no description, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_line_no_description import InvoiceLineNoDescription


def invoice_line_no_description_text(report: InvoiceLineNoDescription) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice line says what the care was.",
        ["Invoice", "Funder", "Client", "Minutes", "Money"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.client_reference,
            str(row.minutes),
            money(row.amount_cents),
        ],
    )
    return f"{body}\n  {report.lines} invoice lines describe nothing"


def invoice_line_no_description_csv(report: InvoiceLineNoDescription) -> str:
    """The same rows as a file."""
    return csv_text(
        ["number", "funder_reference", "client_reference", "minutes", "amount_cents"],
        [
            [
                row.number,
                row.funder_reference,
                row.client_reference,
                str(row.minutes),
                str(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
