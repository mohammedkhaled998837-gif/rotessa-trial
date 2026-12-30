"""Absence month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_trend import AbsenceTrend


def absence_trend_text(trend: AbsenceTrend) -> str:
    """Each month's absence, the days it cost and the carers it touched."""
    body = listing(
        trend.months,
        "No months in the window.",
        ["Month", "Spells", "Days lost", "Carers"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.spells),
            str(month.days),
            str(month.carers),
        ],
    )
    return f"{body}\n  {trend.days} days lost across {trend.spells} stretches"


def absence_trend_csv(trend: AbsenceTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "spells", "days", "carers"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.spells),
                str(month.days),
                str(month.carers),
            ]
            for month in trend.months
        ],
    )
