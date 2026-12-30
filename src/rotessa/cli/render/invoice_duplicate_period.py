"""Periods billed twice, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_duplicate_period import InvoiceDuplicatePeriod


def invoice_duplicate_period_text(report: InvoiceDuplicatePeriod) -> str:
    """By funder."""
    body = listing(
        report.rows,
        "Every period is billed once.",
        ["Funder", "From", "To", "Invoices", "Numbers", "Claimed"],
        lambda row: [
            row.funder_reference,
            row.period_start.isoformat(),
            row.period_end.isoformat(),
            str(row.invoices),
            row.numbers,
            money(row.claimed_cents),
        ],
    )
    return (
        f"{body}\n  {report.periods} periods are claimed by more than one live invoice, "
        f"{report.extra_invoices} invoices more than there should be, "
        f"{money(report.claimed_cents)} claimed in all"
    )


def invoice_duplicate_period_csv(report: InvoiceDuplicatePeriod) -> str:
    """The same rows as a file."""
    return csv_text(
        ["funder_reference", "period_start", "period_end", "invoices", "numbers", "claimed"],
        [
            [
                row.funder_reference,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                str(row.invoices),
                row.numbers,
                f"{row.claimed_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
