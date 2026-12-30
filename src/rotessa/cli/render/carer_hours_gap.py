"""The contracted hours against the delivered ones, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_hours_gap import CarerHoursGap


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    sign = "-" if minutes < 0 else ""
    counted = abs(minutes)
    return f"{sign}{counted // 60}.{counted % 60:02d}"


def carer_hours_gap_text(report: CarerHoursGap) -> str:
    """Each month's contracted hours, the hours delivered and the gap."""
    body = listing(
        report.rows,
        "No months in the window.",
        ["Month", "Contracted", "Delivered", "Gap", "Short"],
        lambda row: [
            row.month_start.isoformat()[:7],
            _hours(row.contracted_minutes),
            _hours(row.delivered_minutes),
            _hours(row.gap_minutes),
            percent(row.gap_bp),
        ],
    )
    return f"{body}\n  {_hours(report.gap_minutes)} hours between the promise and the work"


def carer_hours_gap_csv(report: CarerHoursGap) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "contracted_minutes", "delivered_minutes", "gap_minutes", "gap_bp"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.contracted_minutes),
                str(row.delivered_minutes),
                str(row.gap_minutes),
                str(row.gap_bp),
            ]
            for row in report.rows
        ],
    )
