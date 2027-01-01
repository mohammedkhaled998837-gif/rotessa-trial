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

from rotessa.domain.timeframe import check_window, month_start, month_starts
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


def unassigned_hours(database: Database, *, start: date, end: date) -> UnassignedHours:
    """How many hours each month of the window had nobody booked for."""
    check_window(start, end)
    open_visits: Sequence[Visit] = visit_store.unassigned_between(database, start=start, end=end)
    all_visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)

    months: list[UnassignedMonth] = []
    for month in month_starts(start, end):
        nobody = [
            visit
            for visit in open_visits
            if month_start(visit.visit_date) == month and visit.carer_id is None
        ]
        due = [visit for visit in all_visits if month_start(visit.visit_date) == month]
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
