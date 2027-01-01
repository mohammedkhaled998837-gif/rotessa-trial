"""The size of the invoices issued, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_size import InvoiceSizeReport


def invoice_size_table(report: InvoiceSizeReport) -> ReportTable:
    """Each month's invoices, what they came to and the average one."""
    return ReportTable(
        fields=["month", "invoices", "billed_cents", "average_cents", "largest_cents"],
        rows=[
            (
                month.month_start.isoformat()[:7],
                month.invoices,
                month.billed_cents,
                month.average_cents,
                month.largest_cents,
            )
            for month in report.months
        ],
        headings=["Month", "Invoices", "Billed", "Average", "Largest"],
        empty="No months in the window.",
        total=(f"{report.invoices} invoices for {money(report.billed_cents)}"),
        display_rows=[
            [
                month.month_start.isoformat()[:7],
                str(month.invoices),
                money(month.billed_cents),
                money(month.average_cents),
                money(month.largest_cents),
            ]
            for month in report.months
        ],
    )
