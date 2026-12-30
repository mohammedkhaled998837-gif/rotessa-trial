"""The size of the invoices issued, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_size import InvoiceSizeReport


def invoice_size_text(report: InvoiceSizeReport) -> str:
    """Each month's invoices, what they came to and the average one."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Invoices", "Billed", "Average", "Largest"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.invoices),
            money(month.billed_cents),
            money(month.average_cents),
            money(month.largest_cents),
        ],
    )
    return f"{body}\n  {report.invoices} invoices for {money(report.billed_cents)}"


def invoice_size_csv(report: InvoiceSizeReport) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "invoices", "billed_cents", "average_cents", "largest_cents"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.invoices),
                str(month.billed_cents),
                str(month.average_cents),
                str(month.largest_cents),
            ]
            for month in report.months
        ],
    )
