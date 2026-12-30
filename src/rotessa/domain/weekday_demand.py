"""Which days of the week the care falls on, and how well each one is covered.

A cover report answers for a window and an uncovered report answers for the visits nobody
is on; neither says that Tuesdays are thin and Sundays are impossible. The week has a
shape, and the shape is what a rota is built around: the same agency can be comfortably
staffed on a Wednesday and short every Monday, and only a weekday view says so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The weekday names in the order the report reads them, Monday first.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

#: The states in which somebody was on the visit, which is what cover means.
COVERED_STATES = ("assigned", "in_progress", "completed")


@dataclass(frozen=True, slots=True)
class WeekdayDemand:
    """One weekday's visits: how many were scheduled, covered, missed and cancelled."""

    weekday: str
    scheduled: int
    covered: int
    missed: int
    cancelled: int

    @property
    def cover_bp(self) -> int:
        """The share of the day's visits somebody was on, in basis points."""
        if self.scheduled <= 0:
            return 0
        return (self.covered * 10_000) // self.scheduled


def weekday_demand(database: Database, *, start: date, end: date) -> list[WeekdayDemand]:
    """Every weekday the window touches, Monday first, with the days nobody visits left in.

    A weekday with no visits is kept: a day the agency does not work is a fact about the
    contract, and dropping it would make a five-day service look like a seven-day one.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    totals: dict[int, dict[str, int]] = {}
    for weekday, state, count in visit_store.count_by_weekday(database, start=start, end=end):
        totals.setdefault(weekday, {})[state] = count
    rows: list[WeekdayDemand] = []
    for index, name in enumerate(WEEKDAYS):
        counts = totals.get(index, {})
        scheduled = sum(counts.values())
        rows.append(
            WeekdayDemand(
                weekday=name,
                scheduled=scheduled,
                covered=sum(counts.get(state, 0) for state in COVERED_STATES),
                missed=counts.get("missed", 0),
                cancelled=counts.get("cancelled", 0),
            )
        )
    return rows
