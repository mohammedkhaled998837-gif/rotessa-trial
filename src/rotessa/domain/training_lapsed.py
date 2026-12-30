"""Which carers are carrying a course that has run out, and for how long.

The training expiry report says when courses run out and the compliance report says who is short
of one now. Neither names the carer and the course: a carer whose first aid lapsed in March is a
rostering problem in April, and a count of lapsed courses does not say who to book.

A course counts as lapsed when its expiry is on or before the day the report is run, read from the
latest record of that course for the carer, so a refresher already done is not counted.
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


@dataclass(frozen=True, slots=True)
class LapsedCourse:
    """One carer and one course that has run out."""

    carer_reference: str
    course: str
    expired_on: date
    lapsed_days: int


@dataclass(frozen=True, slots=True)
class TrainingLapsed:
    """Every lapsed course, the longest lapsed first."""

    as_of: date
    rows: tuple[LapsedCourse, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def longest_days(self) -> int:
        return max((row.lapsed_days for row in self.rows), default=0)


def training_lapsed(
    database: Database, *, as_of: date, lookback_days: int = 1095
) -> TrainingLapsed:
    """Which carer courses have run out as of a day."""
    records: Sequence[Training] = training_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    latest: dict[tuple[str, TrainingCourse], Training] = {}
    for record in records:
        key = (record.carer_id, record.course)
        held = latest.get(key)
        if held is None or record.completed_on > held.completed_on:
            latest[key] = record

    rows: list[LapsedCourse] = []
    for (carer_id, course), record in latest.items():
        expired_on = record.expires_on
        if expired_on is None or expired_on > as_of:
            continue
        rows.append(
            LapsedCourse(
                carer_reference=_reference(database, carer_id),
                course=str(course),
                expired_on=expired_on,
                lapsed_days=(as_of - expired_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.lapsed_days, row.carer_reference, row.course))
    return TrainingLapsed(as_of=as_of, rows=tuple(rows))


def _reference(database: Database, carer_id: str) -> str:
    """The carer's reference, as the rest of the desk reads them."""
    return carer_store.get(database, carer_id).reference
