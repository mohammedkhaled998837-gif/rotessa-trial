"""The invoices whose page does not add up to their total."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_total_mismatch import TotalMismatchReport


def invoice_total_mismatch_table(report: TotalMismatchReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "number",
            "subtotal_cents",
            "lines_total_cents",
            "tax_cents",
            "retained_cents",
            "total_cents",
            "difference_cents",
        ],
        rows=[
            (
                row.number,
                row.subtotal_cents,
                row.lines_total_cents,
                row.tax_cents,
                row.retained_cents,
                row.total_cents,
                row.difference_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Subtotal", "Lines", "Tax", "Retained", "Total", "Difference"],
        empty="Every invoice adds up to its own total.",
        total=(
            f"{report.invoices} invoices do not add up: "
            f"{money(report.over_cents)} over the total, {money(report.short_cents)} under it"
        ),
        display_rows=[
            [
                row.number,
                money(row.subtotal_cents),
                money(row.lines_total_cents),
                money(row.tax_cents),
                money(row.retained_cents),
                money(row.total_cents),
                money(row.difference_cents),
            ]
            for row in report.rows
        ],
    )
