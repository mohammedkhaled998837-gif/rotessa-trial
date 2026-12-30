"""The volume of care week by week, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visits_by_week import WeekVolume


def visits_by_week_text(rows: Sequence[WeekVolume]) -> str:
    """Each week's visits, with the share somebody was on."""
    body = listing(
        rows,
        "No visits fell in the window.",
        ["Week of", "Scheduled", "Covered", "Missed", "Cancelled", "Cover"],
        lambda row: [
            row.week_start.isoformat(),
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


def visits_by_week_csv(rows: Sequence[WeekVolume]) -> str:
    """The same rows as a file, one week each."""
    return csv_text(
        ["week_of", "scheduled", "covered", "missed", "cancelled", "cover_percent"],
        [
            [
                row.week_start.isoformat(),
                str(row.scheduled),
                str(row.covered),
                str(row.missed),
                str(row.cancelled),
                f"{row.cover_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
