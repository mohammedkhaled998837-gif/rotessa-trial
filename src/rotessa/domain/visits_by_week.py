"""The volume of care week by week, and how much of it was covered.

A cover report answers for a window as one number, which hides the shape inside it: a
month can be 96% covered and still have had two weeks at 80%. The week is the unit a rota
is written in and the unit a funder's review asks about, so the same three states are read
a week at a time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain.timeframe import week_bounds
from rotessa.errors import InputError
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which somebody was on the visit, which is what cover means.
COVERED_STATES = ("assigned", "in_progress", "completed")


@dataclass(frozen=True, slots=True)
class WeekVolume:
    """One week's visits: how many were scheduled, covered and missed."""

    week_start: date
    scheduled: int
    covered: int
    missed: int
    cancelled: int

    @property
    def cover_bp(self) -> int:
        """The share of the week's visits somebody was on, in basis points."""
        if self.scheduled <= 0:
            return 0
        return (self.covered * 10_000) // self.scheduled


def visits_by_week(database: Database, *, start: date, end: date) -> list[WeekVolume]:
    """Every week the window touches, Monday first, with the weeks nobody visits kept.

    A week with no visits is kept: a gap in the volume is either a holiday or a contract
    that stopped, and a trend that drops the empty weeks cannot tell the two apart.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counts: dict[date, dict[str, int]] = {}
    for visit in visit_store.between(database, start=start, end=end):
        monday = week_bounds(visit.visit_date)[0]
        entry = counts.setdefault(monday, {})
        entry[visit.state.value] = entry.get(visit.state.value, 0) + 1
    weeks: list[WeekVolume] = []
    monday = week_bounds(start)[0]
    while monday <= end:
        entry = counts.get(monday, {})
        weeks.append(
            WeekVolume(
                week_start=monday,
                scheduled=sum(entry.values()),
                covered=sum(entry.get(state, 0) for state in COVERED_STATES),
                missed=entry.get("missed", 0),
                cancelled=entry.get("cancelled", 0),
            )
        )
        monday = monday + timedelta(days=7)
    return weeks
