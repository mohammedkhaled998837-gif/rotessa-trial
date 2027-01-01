"""Invoices written off past their total, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.write_off_over_total import WriteOffOverTotalReport


def write_off_over_total_table(report: WriteOffOverTotalReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "written_off_cents",
            "excess_cents",
        ],
        rows=[
            (
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.total_cents,
                row.written_off_cents,
                row.excess_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Total", "Written off", "Excess"],
        empty="No invoice is written off for more than it asks for.",
        total=(
            f"{report.invoices} invoices were written off for {money(report.excess_cents)} "
            "more than they ask for"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.written_off_cents),
                money(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
