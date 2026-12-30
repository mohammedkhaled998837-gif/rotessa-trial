"""Unbilled stretches between invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_period_gap import InvoicePeriodGap


def invoice_period_gap_text(report: InvoicePeriodGap) -> str:
    """By funder."""
    body = listing(
        report.rows,
        "Every day of care falls inside an invoice.",
        ["Funder", "After", "Ends", "Before", "Starts", "Days unbilled"],
        lambda row: [
            row.funder_reference,
            row.before_number,
            row.before_end.isoformat(),
            row.after_number,
            row.after_start.isoformat(),
            str(row.days),
        ],
    )
    return (
        f"{body}\n  {report.gaps} stretches of {report.days} days across {report.funders} funders "
        "fall between two invoices and were never billed"
    )


def invoice_period_gap_csv(report: InvoicePeriodGap) -> str:
    """The same rows as a file."""
    return csv_text(
        ["funder_reference", "before_number", "before_end", "after_number", "after_start", "days"],
        [
            [
                row.funder_reference,
                row.before_number,
                row.before_end.isoformat(),
                row.after_number,
                row.after_start.isoformat(),
                str(row.days),
            ]
            for row in report.rows
        ],
    )
