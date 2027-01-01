"""What an hour of care leaves after the pay, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.margin_per_hour import MarginPerHour


def margin_per_hour_table(report: MarginPerHour) -> ReportTable:
    """Each month's revenue, pay, hours and what an hour left."""
    return ReportTable(
        fields=[
            "month",
            "revenue_cents",
            "cost_cents",
            "margin_cents",
            "delivered_minutes",
            "margin_per_hour_cents",
        ],
        rows=[
            (
                month.month_start.isoformat()[:7],
                month.revenue_cents,
                month.cost_cents,
                month.margin_cents,
                month.delivered_minutes,
                month.margin_per_hour_cents,
            )
            for month in report.months
        ],
        headings=["Month", "Revenue", "Pay", "Hours", "An hour"],
        empty="No months in the window.",
        total=(f"{money(report.margin_per_hour_cents)} an hour across the window"),
        display_rows=[
            [
                month.month_start.isoformat()[:7],
                money(month.revenue_cents),
                money(month.cost_cents),
                signed_hours(month.delivered_minutes),
                "-" if month.delivered_minutes == 0 else money(month.margin_per_hour_cents),
            ]
            for month in report.months
        ],
    )
