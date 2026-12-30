"""Invoices whose lines claim more minutes than they carry."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_line_minutes_over_total import LineMinutesOverTotalReport


def invoice_line_minutes_over_total_text(report: LineMinutesOverTotalReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice's lines claim no more minutes than the invoice carries.",
        ["Invoice", "Funder", "Minutes billed", "On the lines", "Excess"],
        lambda row: [
            row.number,
            row.funder_reference,
            str(row.minutes_billed),
            str(row.on_the_lines),
            str(row.excess_minutes),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices bill {report.excess_minutes} more minutes on their "
        "lines than they carry"
    )


def invoice_line_minutes_over_total_csv(report: LineMinutesOverTotalReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["invoice_id", "number", "funder_reference", "minutes_billed", "on_the_lines", "excess"],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.minutes_billed),
                str(row.on_the_lines),
                str(row.excess_minutes),
            ]
            for row in report.rows
        ],
    )
