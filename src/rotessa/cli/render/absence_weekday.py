"""Absence by day of the week, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_weekday import WeekdayPattern


def absence_weekday_text(pattern: WeekdayPattern) -> str:
    """Each weekday, Monday first, with the days it lost."""
    body = listing(
        pattern.weekdays,
        "No absence in the window.",
        ["Weekday", "Spells started", "Days lost"],
        lambda row: [row.weekday, str(row.spells), str(row.days)],
    )
    return f"{body}\n  {pattern.days} days lost across {pattern.spells} stretches"


def absence_weekday_csv(pattern: WeekdayPattern) -> str:
    """The same rows as a file, one weekday each."""
    return csv_text(
        ["weekday", "spells", "days"],
        [[row.weekday, str(row.spells), str(row.days)] for row in pattern.weekdays],
    )
