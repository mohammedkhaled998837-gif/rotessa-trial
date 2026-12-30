"""Complaints month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_trend import ComplaintTrend


def complaint_trend_text(trend: ComplaintTrend) -> str:
    """Each month's complaints, how many closed and how long they took."""
    body = listing(
        trend.months,
        "No months in the window.",
        ["Month", "Received", "Closed", "Days to close"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.received),
            str(month.closed),
            "-" if month.closed == 0 else str(month.average_days),
        ],
    )
    return (
        f"{body}\n  {trend.received} received, {trend.closed} closed, "
        f"{trend.average_days} days on average"
    )


def complaint_trend_csv(trend: ComplaintTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "received", "closed", "closed_days", "average_days"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.received),
                str(month.closed),
                str(month.closed_days),
                str(month.average_days),
            ]
            for month in trend.months
        ],
    )
