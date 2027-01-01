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

from rotessa.domain.timeframe import check_window, days_inside, last_of_month, month_starts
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


def pause_days(database: Database, *, start: date, end: date) -> PauseDays:
    """How many days each month of the window had care suspended."""
    check_window(start, end)
    records: Sequence[ClientPause] = pause_store.spanning_between(database, start=start, end=end)

    months: list[PauseMonth] = []
    for month in month_starts(start, end):
        last_day = last_of_month(month)
        inside = [
            pause for pause in records if pause.starts_on <= last_day and pause.ends_on >= month
        ]
        months.append(
            PauseMonth(
                month_start=month,
                month_end=last_day,
                pauses=len(inside),
                days=sum(
                    days_inside(pause.starts_on, pause.ends_on, start=month, end=last_day)
                    for pause in inside
                ),
                clients=len({pause.client_id for pause in inside}),
            )
        )
    return PauseDays(months=tuple(months))
