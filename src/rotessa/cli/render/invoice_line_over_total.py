"""Invoices whose lines add up to too much."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_line_over_total import InvoiceLineOverTotalReport


def invoice_line_over_total_table(report: InvoiceLineOverTotalReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "billed_cents",
            "excess_cents",
        ],
        rows=[
            (
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.total_cents,
                row.billed_cents,
                row.excess_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Total", "On the lines", "Excess"],
        empty="Every invoice's lines add up to no more than its total.",
        total=(
            f"{report.invoices} invoices across {report.funders} funders bill "
            f"{money(report.excess_cents)} more on their lines than they ask for"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.billed_cents),
                money(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
