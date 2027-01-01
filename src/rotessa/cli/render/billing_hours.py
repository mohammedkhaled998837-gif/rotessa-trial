"""Delivered hours against billed hours, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.billing_hours import BillingHours


def billing_hours_table(report: BillingHours) -> ReportTable:
    """Each month's delivered minutes, billed minutes and the gap between them."""
    return ReportTable(
        fields=["month", "delivered_minutes", "billed_minutes", "gap_minutes", "gap_bp"],
        rows=[
            (
                month.month_start.isoformat()[:7],
                month.delivered_minutes,
                month.billed_minutes,
                month.gap_minutes,
                month.gap_bp,
            )
            for month in report.months
        ],
        headings=["Month", "Delivered", "Billed", "Gap"],
        empty="No months in the window.",
        total=(
            f"{signed_hours(report.delivered_minutes)}h delivered, "
            f"{signed_hours(report.billed_minutes)}h billed in the window"
        ),
        display_rows=[
            [
                month.month_start.isoformat()[:7],
                signed_hours(month.delivered_minutes),
                signed_hours(month.billed_minutes),
                signed_hours(month.gap_minutes),
            ]
            for month in report.months
        ],
    )
