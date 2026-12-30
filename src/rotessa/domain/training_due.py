"""Which carer courses run out soon, named per carer and course.

The training expiry report counts a month's renewals and the lapsed report names what has already
gone. The carer who needs booking this week sits between them: a course expiring in nine days is not
lapsed yet, and a monthly count does not say who to ring.

A course is due when its expiry falls after the day the report is run and no later than the horizon,
read from the latest record of that course for the carer.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.specs.enums import TrainingCourse
from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training

#: The days ahead a course counts as due within.
DEFAULT_HORIZON_DAYS = 30


@dataclass(frozen=True, slots=True)
class DueCourse:
    """One carer and one course running out soon."""

    carer_reference: str
    course: str
    expires_on: date
    days_left: int


@dataclass(frozen=True, slots=True)
class TrainingDue:
    """Every course due inside the horizon, the soonest first."""

    as_of: date
    horizon_days: int
    rows: tuple[DueCourse, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def training_due(
    database: Database,
    *,
    as_of: date,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> TrainingDue:
    """Which carer courses run out inside the horizon."""
    horizon = as_of + timedelta(days=horizon_days)
    records: Sequence[Training] = training_store.between(
        database, start=as_of - timedelta(days=1095), end=horizon
    )

    latest: dict[tuple[str, TrainingCourse], Training] = {}
    for record in records:
        key = (record.carer_id, record.course)
        held = latest.get(key)
        if held is None or record.completed_on > held.completed_on:
            latest[key] = record

    rows: list[DueCourse] = []
    for (carer_id, course), record in latest.items():
        expires_on = record.expires_on
        if expires_on is None or expires_on <= as_of or expires_on > horizon:
            continue
        rows.append(
            DueCourse(
                carer_reference=carer_store.get(database, carer_id).reference,
                course=str(course),
                expires_on=expires_on,
                days_left=(expires_on - as_of).days,
            )
        )
    rows.sort(key=lambda row: (row.expires_on, row.carer_reference, row.course))
    return TrainingDue(as_of=as_of, horizon_days=horizon_days, rows=tuple(rows))
