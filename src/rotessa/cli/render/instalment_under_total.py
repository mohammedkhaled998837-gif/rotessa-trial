"""Invoices whose instalments add up to too little."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.instalment_under_total import InstalmentUnderTotalReport


def instalment_under_total_table(report: InstalmentUnderTotalReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "scheduled_cents",
            "short_cents",
        ],
        rows=[
            (
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.total_cents,
                row.scheduled_cents,
                row.short_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Total", "Scheduled", "Short"],
        empty="Every instalment schedule adds up to its whole invoice.",
        total=(
            f"{report.invoices} invoices carry instalment schedules that leave "
            f"{money(report.short_cents)} with no day to collect it"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.scheduled_cents),
                money(row.short_cents),
            ]
            for row in report.rows
        ],
    )
