"""Which carer courses run out in each month, and how many carers that leaves short.

The training list shows what each carer has done and the training compliance report shows who is
short of a course now. Neither shows the month a batch runs out together: a month with a dozen
refreshers in it is a month of booking trainers, and a month where most of them are the same course
is one booking away from being closed.

Courses are counted against the month they expire in, and a carer is counted once for each month
they appear in, so the carer figure is people to book rather than courses to book.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training


@dataclass(frozen=True, slots=True)
class TrainingMonth:
    """One month and the courses running out in it."""

    month_start: date
    courses: int
    carers: int
    kinds: tuple[tuple[str, int], ...]

    @property
    def worst_kind(self) -> str | None:
        """The course with the most refreshers due, or None for a quiet month."""
        if not self.kinds:
            return None
        return sorted(self.kinds, key=lambda pair: (-pair[1], pair[0]))[0][0]


@dataclass(frozen=True, slots=True)
class TrainingExpiry:
    """The months of the window and the courses running out in each."""

    months: tuple[TrainingMonth, ...]

    @property
    def courses(self) -> int:
        return sum(month.courses for month in self.months)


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


def training_expiry(database: Database, *, start: date, end: date) -> TrainingExpiry:
    """Which courses run out in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[Training] = training_store.between(
        database, start=start - timedelta(days=366), end=end
    )

    months: list[TrainingMonth] = []
    for month in _span(start, end):
        in_month = [
            record
            for record in records
            if record.expires_on is not None and _month_start(record.expires_on) == month
        ]
        counts: dict[TrainingCourse, int] = {}
        for record in in_month:
            counts[record.course] = counts.get(record.course, 0) + 1
        months.append(
            TrainingMonth(
                month_start=month,
                courses=len(in_month),
                carers=len({record.carer_id for record in in_month}),
                kinds=tuple(
                    sorted(
                        ((str(course), count) for course, count in counts.items()),
                        key=lambda pair: (-pair[1], pair[0]),
                    )
                ),
            )
        )
    return TrainingExpiry(months=tuple(months))
