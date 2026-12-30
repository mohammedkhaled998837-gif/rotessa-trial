"""The courses with no certificate number.

A course is recorded with the certificate that proves it. The number is what an inspector checks
when the paper is in a folder, and what a re-booking asks for. A course with no number is a claim
the agency cannot evidence, and every report that counts training counts it as done.

A course counts when it carries no certificate reference.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CourseWithoutReference:
    """One course with nothing to check it against."""

    carer_reference: str
    carer_name: str
    course: str
    completed_on: date


@dataclass(frozen=True, slots=True)
class TrainingNoReference:
    """Every course with no certificate number, by carer."""

    rows: tuple[CourseWithoutReference, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)


def training_no_reference(database: Database) -> TrainingNoReference:
    """Which courses carry no certificate number."""
    rows: list[CourseWithoutReference] = []
    for carer in carer_store.list_carers(database):
        for course in training_store.for_carer(database, carer.id):
            if course.reference.strip():
                continue
            rows.append(
                CourseWithoutReference(
                    carer_reference=carer.reference,
                    carer_name=carer.name,
                    course=str(course.course),
                    completed_on=course.completed_on,
                )
            )
    rows.sort(key=lambda row: (row.carer_reference, row.course))
    return TrainingNoReference(rows=tuple(rows))
