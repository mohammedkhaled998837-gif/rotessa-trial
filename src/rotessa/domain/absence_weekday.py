"""Which days of the week a team is away on.

The absence reports say who was away and why. Neither says when, and the day is the part
a coordinator can staff: sickness that lands on Mondays and Fridays is a different problem
from sickness spread evenly, and a team whose days off cluster at the end of the week
needs cover built into the rota rather than found on the morning.

The days counted are the days of the window each absence covered, so an absence that
started before the window is counted for the part that falls inside it, and a stretch that
ran across a weekend puts its days on the weekend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store.database import Database

#: The weekdays in the order a rota reads them, Monday first.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True, slots=True)
class WeekdayAbsence:
    """One weekday, the stretches that started on it, and the days it lost."""

    weekday: str
    spells: int
    days: int


@dataclass(frozen=True, slots=True)
class WeekdayPattern:
    """A window's absence, Monday first, with the quiet weekdays kept."""

    weekdays: tuple[WeekdayAbsence, ...]

    @property
    def days(self) -> int:
        return sum(row.days for row in self.weekdays)

    @property
    def spells(self) -> int:
        return sum(row.spells for row in self.weekdays)


def absence_by_weekday(database: Database, *, start: date, end: date) -> WeekdayPattern:
    """The absence days in the window, counted on the weekday they fell on."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days = [0] * 7
    spells = [0] * 7
    for absence in absence_store.between(database, start=start, end=end):
        if start <= absence.starts_on <= end:
            spells[absence.starts_on.weekday()] += 1
        first = max(absence.starts_on, start)
        last = min(absence.ends_on or end, end)
        day = first
        while day <= last:
            days[day.weekday()] += 1
            day += timedelta(days=1)
    return WeekdayPattern(
        weekdays=tuple(
            WeekdayAbsence(weekday=name, spells=spells[index], days=days[index])
            for index, name in enumerate(WEEKDAYS)
        )
    )
