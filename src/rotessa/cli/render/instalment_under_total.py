"""Invoices whose instalments add up to too little."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.instalment_under_total import InstalmentUnderTotalReport


def instalment_under_total_text(report: InstalmentUnderTotalReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every instalment schedule adds up to its whole invoice.",
        ["Invoice", "Funder", "Total", "Scheduled", "Short"],
        lambda row: [
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.scheduled_cents),
            money(row.short_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices carry instalment schedules that leave "
        f"{money(report.short_cents)} with no day to collect it"
    )


def instalment_under_total_csv(report: InstalmentUnderTotalReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "scheduled_cents",
            "short_cents",
        ],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.total_cents),
                str(row.scheduled_cents),
                str(row.short_cents),
            ]
            for row in report.rows
        ],
    )
