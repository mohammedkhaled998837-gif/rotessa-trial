"""Invoices whose instalments add up to too much."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.instalment_over_total import InstalmentOverTotalReport


def instalment_over_total_text(report: InstalmentOverTotalReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every instalment schedule adds up to no more than its invoice.",
        ["Invoice", "Funder", "Total", "Scheduled", "Excess"],
        lambda row: [
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.scheduled_cents),
            money(row.excess_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices carry instalment schedules for "
        f"{money(report.excess_cents)} more than they ask for"
    )


def instalment_over_total_csv(report: InstalmentOverTotalReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "scheduled_cents",
            "excess_cents",
        ],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.total_cents),
                str(row.scheduled_cents),
                str(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
