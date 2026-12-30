"""How many incidents happen a month, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_trend import IncidentMonth


def incident_trend_text(rows: Sequence[IncidentMonth]) -> str:
    """Each month's incidents by severity, earliest first."""
    body = listing(
        rows,
        "No months in the window.",
        ["Month", "Low", "Medium", "High", "Total", "Serious"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.low),
            str(row.medium),
            str(row.high),
            str(row.incidents),
            f"{row.high_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  {sum(row.incidents for row in rows)} incidents in the window"


def incident_trend_csv(rows: Sequence[IncidentMonth]) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "low", "medium", "high", "total", "serious_percent"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.low),
                str(row.medium),
                str(row.high),
                str(row.incidents),
                f"{row.high_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
