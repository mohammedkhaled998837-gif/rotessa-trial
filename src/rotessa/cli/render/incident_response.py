"""How long incidents stay open, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_response import ResponseTrend


def incident_response_text(trend: ResponseTrend) -> str:
    """Each month's incidents, the ones closed and the days they took."""
    body = listing(
        trend.months,
        "No months in the window.",
        ["Month", "Incidents", "Closed", "Open", "Days to close"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.incidents),
            str(month.closed),
            str(month.open),
            "-" if month.closed == 0 else str(month.average_days),
        ],
    )
    return f"{body}\n  {trend.incidents} incidents, {trend.open} still open"


def incident_response_csv(trend: ResponseTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "incidents", "closed", "open", "closed_days", "average_days"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.incidents),
                str(month.closed),
                str(month.open),
                str(month.closed_days),
                str(month.average_days),
            ]
            for month in trend.months
        ],
    )
