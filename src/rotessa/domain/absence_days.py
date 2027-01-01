"""How many carer days each month lost to absence, and how many carers were away.

The absence list shows who is away now and the return to work report shows who was talked to.
Neither says how much of a month the rota lost: a month with three short absences and a month with
one long one look the same in a list of names, and only one of them is a cover problem.

Days are counted inside the month they fall in, so an absence that runs from January into
February is split between the two rather than counted whole against the month it started in. An
absence still open is counted up to the end of the month being read.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, days_inside, last_of_month, month_starts
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence


@dataclass(frozen=True, slots=True)
class AbsenceMonth:
    """One month and the rota days it lost."""

    month_start: date
    month_end: date
    absences: int
    days_lost: int
    carers: int
    open_absences: int

    @property
    def average_days(self) -> float | None:
        """How long an absence ran, on average, in this month's share of it."""
        if self.absences == 0:
            return None
        return self.days_lost / self.absences


@dataclass(frozen=True, slots=True)
class AbsenceDays:
    """The months of the window."""

    months: tuple[AbsenceMonth, ...]

    @property
    def days_lost(self) -> int:
        return sum(month.days_lost for month in self.months)


def absence_days(database: Database, *, start: date, end: date) -> AbsenceDays:
    """How many days each month of the window lost to absence."""
    check_window(start, end)
    records: Sequence[Absence] = absence_store.between(database, start=start, end=end)

    months: list[AbsenceMonth] = []
    for month in month_starts(start, end):
        last_day = last_of_month(month)
        inside = [
            absence
            for absence in records
            if absence.starts_on <= last_day
            and (absence.ends_on is None or absence.ends_on >= month)
        ]
        months.append(
            AbsenceMonth(
                month_start=month,
                month_end=last_day,
                absences=len(inside),
                days_lost=sum(
                    days_inside(absence.starts_on, absence.ends_on, start=month, end=last_day)
                    for absence in inside
                ),
                carers=len({absence.carer_id for absence in inside}),
                open_absences=sum(1 for absence in inside if absence.ends_on is None),
            )
        )
    return AbsenceDays(months=tuple(months))
