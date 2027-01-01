"""Unbilled stretches between invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_period_gap import InvoicePeriodGap


def invoice_period_gap_table(report: InvoicePeriodGap) -> ReportTable:
    """By funder."""
    return ReportTable(
        fields=[
            "funder_reference",
            "before_number",
            "before_end",
            "after_number",
            "after_start",
            "days",
        ],
        rows=[
            (
                row.funder_reference,
                row.before_number,
                row.before_end.isoformat(),
                row.after_number,
                row.after_start.isoformat(),
                row.days,
            )
            for row in report.rows
        ],
        headings=["Funder", "After", "Ends", "Before", "Starts", "Days unbilled"],
        empty="Every day of care falls inside an invoice.",
        total=(
            f"{report.gaps} stretches of {report.days} days across {report.funders} funders "
            "fall between two invoices and were never billed"
        ),
    )
