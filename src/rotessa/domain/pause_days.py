"""How many days of care each month had suspended, and how many clients that touched.

The pause list shows who is suspended now and the rota shows what is left to fill. Neither says
how much of a month went by with care suspended: three one-week pauses and one three-week pause look
the same in a list of names, and only one of them is a month of lost hours.

Days are counted inside the month they fall in, so a pause that runs from January into February is
split between the two rather than counted whole against the month it started in.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import pauses as pause_store
from rotessa.store.database import Database
from rotessa.store.records import ClientPause


@dataclass(frozen=True, slots=True)
class PauseMonth:
    """One month and the care it had suspended."""

    month_start: date
    month_end: date
    pauses: int
    days: int
    clients: int

    @property
    def average_days(self) -> float | None:
        """How long a pause ran, on average, in this month's share of it."""
        if self.pauses == 0:
            return None
        return self.days / self.pauses


@dataclass(frozen=True, slots=True)
class PauseDays:
    """The months of the window."""

    months: tuple[PauseMonth, ...]

    @property
    def days(self) -> int:
        return sum(month.days for month in self.months)


def _next_month(month: date) -> date:
    return date(month.year + 1, 1, 1) if month.month == 12 else date(month.year, month.month + 1, 1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = start.replace(day=1)
    while cursor <= end:
        months.append(cursor)
        cursor = _next_month(cursor)
    return tuple(months)


def _days_inside(pause: ClientPause, *, month_start: date, month_end: date) -> int:
    """The pause's days that fall inside the month, counted inclusively."""
    first = max(pause.starts_on, month_start)
    last = min(pause.ends_on, month_end)
    if last < first:
        return 0
    return (last - first).days + 1


def pause_days(database: Database, *, start: date, end: date) -> PauseDays:
    """How many days each month of the window had care suspended."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[ClientPause] = pause_store.spanning_between(database, start=start, end=end)

    months: list[PauseMonth] = []
    for month in _span(start, end):
        last_day = _next_month(month) - (date(2000, 1, 2) - date(2000, 1, 1))
        inside = [
            pause for pause in records if pause.starts_on <= last_day and pause.ends_on >= month
        ]
        months.append(
            PauseMonth(
                month_start=month,
                month_end=last_day,
                pauses=len(inside),
                days=sum(
                    _days_inside(pause, month_start=month, month_end=last_day) for pause in inside
                ),
                clients=len({pause.client_id for pause in inside}),
            )
        )
    return PauseDays(months=tuple(months))
