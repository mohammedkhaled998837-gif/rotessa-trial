"""The courses recorded on a day the carer was away.

A course is sat on a day the carer is at work. One recorded on a day they were away is either a date
keyed in the wrong box or training somebody else attended, and the record says the carer was in two
places on the same day.

A course counts when it was completed in the window and that day falls inside an absence for the
carer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TrainingDuringAbsence:
    """One course sat on a day the carer was away."""

    training_id: str
    carer_reference: str
    course: str
    completed_on: date
    starts_on: date
    ends_on: date
    kind: str


@dataclass(frozen=True, slots=True)
class TrainingDuringAbsenceReport:
    """Every such course."""

    rows: tuple[TrainingDuringAbsence, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def training_during_absence(
    database: Database, *, start: date, end: date
) -> TrainingDuringAbsenceReport:
    """Which courses were sat on a day the carer was away."""
    rows = [
        TrainingDuringAbsence(
            training_id=str(row["training_id"]),
            carer_reference=str(row["carer_reference"]),
            course=str(row["course"]),
            completed_on=date.fromisoformat(str(row["completed_on"])),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            kind=str(row["kind"]),
        )
        for row in training_store.completed_during_an_absence(database, start=start, end=end)
    ]
    return TrainingDuringAbsenceReport(rows=tuple(rows))
