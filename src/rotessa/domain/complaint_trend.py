"""How many complaints come in a month, and how long they take to close.

The open complaint list is this week's work and the outcomes report says how the ones a
period settled ended. Neither says whether the volume is climbing or whether the office is
answering faster than it used to, which is the pair of numbers a contract review asks for.

A month counts the complaints received in it and, of those, the ones that have been closed
by the day the report is read, with the days they took. Reading a month as a cohort keeps
the two numbers about the same complaints: a month's closures are not a month's arrivals,
and mixing them makes a quiet month look slow.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintMonth:
    """One month's complaints: what arrived, and how the closed ones were handled."""

    month_start: date
    received: int
    closed: int
    closed_days: int

    @property
    def average_days(self) -> int:
        """The days a closed complaint took, on average, in whole days."""
        if self.closed == 0:
            return 0
        return self.closed_days // self.closed


@dataclass(frozen=True, slots=True)
class ComplaintTrend:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[ComplaintMonth, ...]

    @property
    def received(self) -> int:
        return sum(month.received for month in self.months)

    @property
    def closed(self) -> int:
        return sum(month.closed for month in self.months)

    @property
    def average_days(self) -> int:
        days = sum(month.closed_days for month in self.months)
        if self.closed == 0:
            return 0
        return days // self.closed


def complaint_trend(database: Database, *, start: date, end: date) -> ComplaintTrend:
    """Complaints received month by month, with the quiet months kept."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    months: dict[date, list[int]] = {}
    first = start.replace(day=1)
    while first <= end:
        months[first] = [0, 0, 0]
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    for complaint in complaint_store.between(database, start=start, end=end):
        entry = months.get(complaint.received_on.replace(day=1))
        if entry is None:
            continue
        entry[0] += 1
        if complaint.closed_on is not None:
            entry[1] += 1
            entry[2] += (complaint.closed_on - complaint.received_on).days
    return ComplaintTrend(
        months=tuple(
            ComplaintMonth(
                month_start=key, received=value[0], closed=value[1], closed_days=value[2]
            )
            for key, value in sorted(months.items())
        )
    )
