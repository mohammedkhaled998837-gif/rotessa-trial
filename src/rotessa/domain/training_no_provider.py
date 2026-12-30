"""The courses recorded with nobody who taught them.

A training record says what the carer was taught, when, and by whom. The provider is who an
inspector rings when the certificate is queried, and it is what a re-booking needs. A course with
no provider is a claim with no source behind it.

A course counts when it carries no provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CourseWithoutProvider:
    """One course with no provider named."""

    carer_reference: str
    carer_name: str
    course: str
    completed_on: date


@dataclass(frozen=True, slots=True)
class TrainingNoProvider:
    """Every course with no provider, by carer."""

    rows: tuple[CourseWithoutProvider, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)


def training_no_provider(database: Database) -> TrainingNoProvider:
    """Which courses name no provider."""
    rows: list[CourseWithoutProvider] = []
    for carer in carer_store.list_carers(database):
        for course in training_store.for_carer(database, carer.id):
            if course.provider.strip():
                continue
            rows.append(
                CourseWithoutProvider(
                    carer_reference=carer.reference,
                    carer_name=carer.name,
                    course=str(course.course),
                    completed_on=course.completed_on,
                )
            )
    rows.sort(key=lambda row: (row.carer_reference, row.course))
    return TrainingNoProvider(rows=tuple(rows))
