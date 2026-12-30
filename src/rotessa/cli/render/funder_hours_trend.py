"""How much of the rota each contract carried, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_hours_trend import FunderHoursTrend


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def funder_hours_trend_text(report: FunderHoursTrend) -> str:
    """Each contract's months, the contract's own months read together."""
    body = listing(
        report.rows,
        "No care was delivered in the window.",
        ["Contract", "Month", "Hours"],
        lambda row: [
            row.funder_reference,
            row.month_start.isoformat()[:7],
            _hours(row.delivered_minutes),
        ],
    )
    return (
        f"{body}\n  {_hours(report.delivered_minutes)} delivered across {report.funders} contracts"
    )


def funder_hours_trend_csv(report: FunderHoursTrend) -> str:
    """The same rows as a file, one contract and month each."""
    return csv_text(
        ["funder_reference", "month", "delivered_minutes"],
        [
            [
                row.funder_reference,
                row.month_start.isoformat()[:7],
                str(row.delivered_minutes),
            ]
            for row in report.rows
        ],
    )
