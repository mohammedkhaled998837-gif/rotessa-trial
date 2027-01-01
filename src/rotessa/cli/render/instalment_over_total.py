"""Invoices whose instalments add up to too much."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.instalment_over_total import InstalmentOverTotalReport


def instalment_over_total_table(report: InstalmentOverTotalReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "scheduled_cents",
            "excess_cents",
        ],
        rows=[
            (
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.total_cents,
                row.scheduled_cents,
                row.excess_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Total", "Scheduled", "Excess"],
        empty="Every instalment schedule adds up to no more than its invoice.",
        total=(
            f"{report.invoices} invoices carry instalment schedules for "
            f"{money(report.excess_cents)} more than they ask for"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.scheduled_cents),
                money(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
