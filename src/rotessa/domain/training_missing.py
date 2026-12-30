"""Which active carers have no record of a given course at all.

The training expiry report says when courses run out and the lapsed report names the ones already
past. Neither finds the carer who never did it: a carer with no safeguarding course on record is not
expired, because nothing was recorded, and the reports read as a compliant team.

A carer counts when they are active on the books and no record of the course names them.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import CarerStatus, TrainingCourse
from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MissingCourse:
    """One active carer with no record of the course."""

    carer_reference: str


@dataclass(frozen=True, slots=True)
class TrainingMissing:
    """The active carers missing the course, and how many are on the books."""

    course: str
    carers_on_books: int
    rows: tuple[MissingCourse, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the active carers with nothing on record."""
        if self.carers_on_books == 0:
            return None
        return self.carers / self.carers_on_books


def training_missing(database: Database, *, course: TrainingCourse) -> TrainingMissing:
    """Which active carers have no record of one course."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)

    rows: list[MissingCourse] = []
    for carer in active:
        done = training_store.latest_per_course(database, carer.id)
        if course in done:
            continue
        rows.append(MissingCourse(carer_reference=carer.reference))
    rows.sort(key=lambda row: row.carer_reference)
    return TrainingMissing(course=str(course), carers_on_books=len(active), rows=tuple(rows))
