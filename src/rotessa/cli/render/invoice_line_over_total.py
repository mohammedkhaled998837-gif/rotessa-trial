"""Invoices whose lines add up to too much."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_line_over_total import InvoiceLineOverTotalReport


def invoice_line_over_total_text(report: InvoiceLineOverTotalReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice's lines add up to no more than its total.",
        ["Invoice", "Funder", "Total", "On the lines", "Excess"],
        lambda row: [
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.billed_cents),
            money(row.excess_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices across {report.funders} funders bill "
        f"{money(report.excess_cents)} more on their lines than they ask for"
    )


def invoice_line_over_total_csv(report: InvoiceLineOverTotalReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["invoice_id", "number", "funder_reference", "total_cents", "billed_cents", "excess_cents"],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.total_cents),
                str(row.billed_cents),
                str(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
