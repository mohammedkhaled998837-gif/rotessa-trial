"""The shape of the week, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.weekday_demand import WeekdayDemand


def weekday_demand_text(rows: Sequence[WeekdayDemand]) -> str:
    """Each weekday's visits, with the share somebody was on underneath."""
    body = listing(
        rows,
        "No visits fell in the window.",
        ["Weekday", "Scheduled", "Covered", "Missed", "Cancelled", "Cover"],
        lambda row: [
            row.weekday,
            str(row.scheduled),
            str(row.covered),
            str(row.missed),
            str(row.cancelled),
            f"{row.cover_bp / 100:.1f}%",
        ],
    )
    scheduled = sum(row.scheduled for row in rows)
    covered = sum(row.covered for row in rows)
    share = (covered * 10_000) // scheduled if scheduled else 0
    return f"{body}\n  {covered} of {scheduled} visits covered ({share / 100:.1f}%)"


def weekday_demand_csv(rows: Sequence[WeekdayDemand]) -> str:
    """The same rows as a file, one weekday each."""
    return csv_text(
        ["weekday", "scheduled", "covered", "missed", "cancelled", "cover_percent"],
        [
            [
                row.weekday,
                str(row.scheduled),
                str(row.covered),
                str(row.missed),
                str(row.cancelled),
                f"{row.cover_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
