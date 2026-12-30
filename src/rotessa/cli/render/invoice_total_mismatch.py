"""The invoices whose page does not add up to their total."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_total_mismatch import TotalMismatchReport


def invoice_total_mismatch_text(report: TotalMismatchReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice adds up to its own total.",
        ["Invoice", "Subtotal", "Lines", "Tax", "Retained", "Total", "Difference"],
        lambda row: [
            row.number,
            money(row.subtotal_cents),
            money(row.lines_total_cents),
            money(row.tax_cents),
            money(row.retained_cents),
            money(row.total_cents),
            money(row.difference_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices do not add up: "
        f"{money(report.over_cents)} over the total, {money(report.short_cents)} under it"
    )


def invoice_total_mismatch_csv(report: TotalMismatchReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "number",
            "subtotal_cents",
            "lines_total_cents",
            "tax_cents",
            "retained_cents",
            "total_cents",
            "difference_cents",
        ],
        [
            [
                row.number,
                str(row.subtotal_cents),
                str(row.lines_total_cents),
                str(row.tax_cents),
                str(row.retained_cents),
                str(row.total_cents),
                str(row.difference_cents),
            ]
            for row in report.rows
        ],
    )
