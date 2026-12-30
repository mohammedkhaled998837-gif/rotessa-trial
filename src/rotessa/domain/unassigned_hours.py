"""How many rota hours each month still had nobody to deliver them.

The unassigned list shows what is open today and the rota gap report compares the plan with what
was delivered. Neither says how the month went: a month that filled everything by the end reads the
same in a list of open visits as a month that never filled a third of its hours.

A visit counts when it is still planned and nobody is booked on it; hours are its own planned
minutes, read against the month the visit is due in, and the share is of every visit due that month
so a bigger month is not read as a worse one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class UnassignedMonth:
    """One month of visits nobody was booked for."""

    month_start: date
    unassigned: int
    minutes: int
    clients: int
    visits: int

    @property
    def hours(self) -> float:
        return self.minutes / 60

    @property
    def share(self) -> float | None:
        """The share of the month's visits that had nobody on them."""
        if self.visits == 0:
            return None
        return self.unassigned / self.visits


@dataclass(frozen=True, slots=True)
class UnassignedHours:
    """The months of the window."""

    months: tuple[UnassignedMonth, ...]

    @property
    def minutes(self) -> int:
        return sum(month.minutes for month in self.months)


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


def unassigned_hours(database: Database, *, start: date, end: date) -> UnassignedHours:
    """How many hours each month of the window had nobody booked for."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    open_visits: Sequence[Visit] = visit_store.unassigned_between(database, start=start, end=end)
    all_visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)

    months: list[UnassignedMonth] = []
    for month in _span(start, end):
        nobody = [
            visit
            for visit in open_visits
            if _month_start(visit.visit_date) == month and visit.carer_id is None
        ]
        due = [visit for visit in all_visits if _month_start(visit.visit_date) == month]
        months.append(
            UnassignedMonth(
                month_start=month,
                unassigned=len(nobody),
                minutes=sum(visit.duration_minutes for visit in nobody),
                clients=len({visit.client_id for visit in nobody}),
                visits=len(due),
            )
        )
    return UnassignedHours(months=tuple(months))
