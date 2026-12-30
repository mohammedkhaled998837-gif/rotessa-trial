"""Delivered hours against billed hours, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.billing_hours import BillingHours


def billing_hours_text(report: BillingHours) -> str:
    """Each month's delivered minutes, billed minutes and the gap between them."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Delivered", "Billed", "Gap"],
        lambda month: [
            month.month_start.isoformat()[:7],
            f"{month.delivered_minutes // 60}.{month.delivered_minutes % 60:02d}",
            f"{month.billed_minutes // 60}.{month.billed_minutes % 60:02d}",
            f"{month.gap_minutes // 60}.{abs(month.gap_minutes) % 60:02d}",
        ],
    )
    return (
        f"{body}\n  {report.delivered_minutes // 60}h delivered, "
        f"{report.billed_minutes // 60}h billed in the window"
    )


def billing_hours_csv(report: BillingHours) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "delivered_minutes", "billed_minutes", "gap_minutes", "gap_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.delivered_minutes),
                str(month.billed_minutes),
                str(month.gap_minutes),
                str(month.gap_bp),
            ]
            for month in report.months
        ],
    )
