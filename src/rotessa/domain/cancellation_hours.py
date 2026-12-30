"""How many visit hours each month lost to cancellation, and how much of the rota that was.

The cancellation list shows what was called off and the visit state counts show how many visits
were cancelled. Neither says what it cost in hours: twenty five-minute calls and four two-hour calls
are the same count and a different week for the rota.

Hours are the cancelled visits' own planned minutes, read against the month the visit was due in,
and the share is of every visit due that month so a bigger month is not read as a worse one.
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
class CancellationMonth:
    """One month of cancelled visits and what they took with them."""

    month_start: date
    cancelled: int
    minutes: int
    clients: int
    visits: int

    @property
    def hours(self) -> float:
        return self.minutes / 60

    @property
    def share(self) -> float | None:
        """The share of the month's visits that was called off."""
        if self.visits == 0:
            return None
        return self.cancelled / self.visits


@dataclass(frozen=True, slots=True)
class CancellationHours:
    """The months of the window."""

    months: tuple[CancellationMonth, ...]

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


def cancellation_hours(database: Database, *, start: date, end: date) -> CancellationHours:
    """How many hours each month lost to a cancelled visit."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    cancelled: Sequence[Visit] = visit_store.cancelled_between(database, start=start, end=end)
    all_visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)

    months: list[CancellationMonth] = []
    for month in _span(start, end):
        dropped = [visit for visit in cancelled if _month_start(visit.visit_date) == month]
        due = [visit for visit in all_visits if _month_start(visit.visit_date) == month]
        months.append(
            CancellationMonth(
                month_start=month,
                cancelled=len(dropped),
                minutes=sum(visit.duration_minutes for visit in dropped),
                clients=len({visit.client_id for visit in dropped}),
                visits=len(due),
            )
        )
    return CancellationHours(months=tuple(months))
