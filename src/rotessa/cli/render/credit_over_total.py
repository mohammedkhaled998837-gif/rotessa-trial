"""Invoices credited past their total, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credit_over_total import CreditOverTotalReport


def credit_over_total_table(report: CreditOverTotalReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "credited_cents",
            "excess_cents",
        ],
        rows=[
            (
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.total_cents,
                row.credited_cents,
                row.excess_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Total", "Credited", "Excess"],
        empty="No invoice is credited for more than it asks for.",
        total=(
            f"{report.invoices} invoices were credited for {money(report.excess_cents)} "
            "more than they ask for"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.credited_cents),
                money(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
