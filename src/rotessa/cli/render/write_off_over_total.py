"""Invoices written off past their total, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_over_total import WriteOffOverTotalReport


def write_off_over_total_text(report: WriteOffOverTotalReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "No invoice is written off for more than it asks for.",
        ["Invoice", "Funder", "Total", "Written off", "Excess"],
        lambda row: [
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.written_off_cents),
            money(row.excess_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices were written off for {money(report.excess_cents)} "
        "more than they ask for"
    )


def write_off_over_total_csv(report: WriteOffOverTotalReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "written_off_cents",
            "excess_cents",
        ],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.total_cents),
                str(row.written_off_cents),
                str(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
