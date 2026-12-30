"""What an hour of care leaves after the pay, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.margin_per_hour import MarginPerHour


def margin_per_hour_text(report: MarginPerHour) -> str:
    """Each month's revenue, pay, hours and what an hour left."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Revenue", "Pay", "Hours", "An hour"],
        lambda month: [
            month.month_start.isoformat()[:7],
            money(month.revenue_cents),
            money(month.cost_cents),
            f"{month.delivered_minutes // 60}.{month.delivered_minutes % 60:02d}",
            "-" if month.delivered_minutes == 0 else money(month.margin_per_hour_cents),
        ],
    )
    return f"{body}\n  {money(report.margin_per_hour_cents)} an hour across the window"


def margin_per_hour_csv(report: MarginPerHour) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        [
            "month",
            "revenue_cents",
            "cost_cents",
            "margin_cents",
            "delivered_minutes",
            "margin_per_hour_cents",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.revenue_cents),
                str(month.cost_cents),
                str(month.margin_cents),
                str(month.delivered_minutes),
                str(month.margin_per_hour_cents),
            ]
            for month in report.months
        ],
    )
