"""Which kind of absence took the rota days, month by month.

The absence days report says how many days a month lost and the absence trend says whether it is
getting worse. Neither says what took them: a month of sickness is a month to look at the work, and
a month of unpaid leave is a month somebody planned. Both read as the same days lost.

Days are counted inside the month they fall in, so an absence across two months is split between
them, and an absence still open is counted up to the end of the month being read.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, days_inside, last_of_month, month_starts
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database
from rotessa.store.records import Absence


@dataclass(frozen=True, slots=True)
class AbsenceKindMonth:
    """One month and the days each kind of absence took."""

    month_start: date
    month_end: date
    days: int
    kinds: tuple[tuple[str, int], ...]

    @property
    def worst_kind(self) -> str | None:
        """The kind that took the most days, or None for a month with nothing lost."""
        if not self.kinds:
            return None
        return sorted(self.kinds, key=lambda pair: (-pair[1], pair[0]))[0][0]

    def days_for(self, kind: AbsenceKind) -> int:
        """How many days one kind took in this month."""
        return dict(self.kinds).get(str(kind), 0)


@dataclass(frozen=True, slots=True)
class AbsenceKindDays:
    """The months of the window."""

    months: tuple[AbsenceKindMonth, ...]

    @property
    def days(self) -> int:
        return sum(month.days for month in self.months)


def absence_kind_days(database: Database, *, start: date, end: date) -> AbsenceKindDays:
    """How many days each kind of absence took in each month of the window."""
    check_window(start, end)
    records: Sequence[Absence] = absence_store.between(database, start=start, end=end)

    months: list[AbsenceKindMonth] = []
    for month in month_starts(start, end):
        last_day = last_of_month(month)
        taken: dict[AbsenceKind, int] = {}
        for absence in records:
            days = days_inside(absence.starts_on, absence.ends_on, start=month, end=last_day)
            if days:
                taken[absence.kind] = taken.get(absence.kind, 0) + days
        months.append(
            AbsenceKindMonth(
                month_start=month,
                month_end=last_day,
                days=sum(taken.values()),
                kinds=tuple(
                    sorted(
                        ((str(kind), days) for kind, days in taken.items()),
                        key=lambda pair: (-pair[1], pair[0]),
                    )
                ),
            )
        )
    return AbsenceKindDays(months=tuple(months))
