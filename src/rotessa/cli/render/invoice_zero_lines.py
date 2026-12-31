"""Invoice lines that bill nothing, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_zero_lines import InvoiceZeroLines


def invoice_zero_lines_text(report: InvoiceZeroLines) -> str:
    """By invoice number."""
    body = listing(
        report.rows,
        "Every funded line has a charge.",
        ["Invoice", "Funder", "Client", "Minutes", "Money"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.client_reference,
            str(row.minutes),
            money(row.amount_cents),
        ],
    )
    return f"{body}\n  {report.lines} funded invoice lines bill nothing"


def invoice_zero_lines_csv(report: InvoiceZeroLines) -> str:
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
