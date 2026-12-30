"""How much of each month the team was away.

The absence reports answer who is away now, why, and which days of the week it lands on.
The month is the unit a review reads, and the shape of the trend matters: a team whose days
lost creep up through the winter is a rota that is too tight, and a single month that
doubles is a bug going round.

Days are counted as the days of the window an absence covered, so a stretch that started
before the window or has not ended yet is counted for the part inside it. A spell is
counted in the month it started, which is the month somebody had to find cover.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class AbsenceMonth:
    """One month's absence: the stretches that started, the days lost and the carers."""

    month_start: date
    spells: int
    days: int
    carers: int


@dataclass(frozen=True, slots=True)
class AbsenceTrend:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[AbsenceMonth, ...]

    @property
    def days(self) -> int:
        return sum(month.days for month in self.months)

    @property
    def spells(self) -> int:
        return sum(month.spells for month in self.months)


def absence_trend(database: Database, *, start: date, end: date) -> AbsenceTrend:
    """The absence in the window, month by month, with the quiet months kept."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    keys: list[date] = []
    first = start.replace(day=1)
    while first <= end:
        keys.append(first)
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    spells = dict.fromkeys(keys, 0)
    days = dict.fromkeys(keys, 0)
    carers: dict[date, set[str]] = {key: set() for key in keys}
    for absence in absence_store.between(database, start=start, end=end):
        if start <= absence.starts_on <= end:
            spells[absence.starts_on.replace(day=1)] += 1
        day = max(absence.starts_on, start)
        last = min(absence.ends_on or end, end)
        while day <= last:
            month = day.replace(day=1)
            if month in days:
                days[month] += 1
                carers[month].add(absence.carer_id)
            day += timedelta(days=1)
    return AbsenceTrend(
        months=tuple(
            AbsenceMonth(
                month_start=key, spells=spells[key], days=days[key], carers=len(carers[key])
            )
            for key in keys
        )
    )
