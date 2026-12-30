"""How much training was completed, month by month.

The training renewals report looks forward at the certificates that are about to lapse and the
course mix says how many carers hold each one. Neither says how much training the agency actually
got through, and a month that completed nothing is the month before the renewals pile up.

The month is the month the certificate was completed, and a certificate is counted once however
many carers share the course.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TrainingMonth:
    """One month's completed certificates."""

    month_start: date
    certificates: int
    carers: int
    courses: int


@dataclass(frozen=True, slots=True)
class TrainingTrend:
    """Every month with a certificate in it, earliest first."""

    rows: tuple[TrainingMonth, ...]

    @property
    def certificates(self) -> int:
        return sum(row.certificates for row in self.rows)


def training_trend(database: Database, *, start: date, end: date) -> TrainingTrend:
    """How much training was completed in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[date, list[set[str]]] = {}
    totals: dict[date, int] = {}
    for training in training_store.between(database, start=start, end=end):
        month = training.completed_on.replace(day=1)
        totals[month] = totals.get(month, 0) + 1
        running = counted.setdefault(month, [set(), set()])
        running[0].add(training.carer_id)
        running[1].add(str(training.course))
    rows = [
        TrainingMonth(
            month_start=month,
            certificates=totals[month],
            carers=len(counted[month][0]),
            courses=len(counted[month][1]),
        )
        for month in totals
    ]
    return TrainingTrend(rows=tuple(sorted(rows, key=lambda row: row.month_start)))
