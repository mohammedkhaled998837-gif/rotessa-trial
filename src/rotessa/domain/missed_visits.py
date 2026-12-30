"""Which visits were due and never delivered, month by month.

The visit state counts say how many visits were completed and the cancellation report says what was
called off. Neither shows the visit nobody turned up for and nobody cancelled: a planned visit whose
day has passed without a completion is care that did not happen.

A visit counts as missed when its day is before the day the report is run and it was neither
completed nor cancelled. Hours are its own planned minutes; the share is of every visit due.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class MissedMonth:
    """One month of visits that never happened."""

    month_start: date
    missed: int
    minutes: int
    clients: int
    visits: int

    @property
    def hours(self) -> float:
        return self.minutes / 60

    @property
    def share(self) -> float | None:
        """The share of the month's visits that was never delivered."""
        if self.visits == 0:
            return None
        return self.missed / self.visits


@dataclass(frozen=True, slots=True)
class MissedVisits:
    """The months of the window."""

    as_of: date
    months: tuple[MissedMonth, ...]

    @property
    def minutes(self) -> int:
        return sum(month.minutes for month in self.months)

    @property
    def missed(self) -> int:
        return sum(month.missed for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def missed_visits(
    database: Database, *, start: date, end: date, as_of: date | None = None
) -> MissedVisits:
    """Which visits were due and never delivered in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    run_on = end if as_of is None else as_of
    due: Sequence[Visit] = visit_store.between(database, start=start, end=end)

    months: list[MissedMonth] = []
    for month in _span(start, end):
        in_month = [visit for visit in due if _month_start(visit.visit_date) == month]
        missed = [
            visit
            for visit in in_month
            if visit.visit_date < run_on
            and visit.state is not VisitState.COMPLETED
            and visit.state is not VisitState.CANCELLED
        ]
        months.append(
            MissedMonth(
                month_start=month,
                missed=len(missed),
                minutes=sum(visit.duration_minutes for visit in missed),
                clients=len({visit.client_id for visit in missed}),
                visits=len(in_month),
            )
        )
    return MissedVisits(as_of=run_on, months=tuple(months))
