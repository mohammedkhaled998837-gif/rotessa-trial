"""The courses recorded with no expiry date, so no renewal can ever be chased.

The expiring and lapsed reports both read an expiry date. A course written down without one never
expires, so it never appears in either: the carer looks trained for good, the renewal diary stays
empty, and the file cannot answer when the certificate runs out.

A course counts when it was recorded with no expiry date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CourseWithoutExpiry:
    """One training record that can never come due."""

    carer_reference: str
    carer_name: str
    course: str
    completed_on: date


@dataclass(frozen=True, slots=True)
class TrainingNoExpiry:
    """Every course with no expiry date, by carer reference."""

    rows: tuple[CourseWithoutExpiry, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def training_no_expiry(database: Database) -> TrainingNoExpiry:
    """Which training records carry no expiry date."""
    rows: list[CourseWithoutExpiry] = []
    for carer in carer_store.list_carers(database):
        for course in training_store.for_carer(database, carer.id):
            if course.expires_on is not None:
                continue
            rows.append(
                CourseWithoutExpiry(
                    carer_reference=carer.reference,
                    carer_name=carer.name,
                    course=str(course.course),
                    completed_on=course.completed_on,
                )
            )
    rows.sort(key=lambda row: (row.carer_reference, row.course))
    return TrainingNoExpiry(rows=tuple(rows))
