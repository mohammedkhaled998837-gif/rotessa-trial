"""The courses that ran out before the day they were completed.

A course is taken on one day and runs out on a later one. A record whose expiry is before the day
it was completed is a date keyed in the wrong box: the training reads as current on the day the
carer sat it, and the clearance it stands for was already lapsed.

A course counts when it was completed in the window, it has an expiry day, and that day is before
the day it was completed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TrainingExpiredBeforeCompletion:
    """One course that ran out before it was sat."""

    training_id: str
    carer_reference: str
    course: str
    completed_on: date
    expires_on: date

    @property
    def days_short(self) -> int:
        return (self.completed_on - self.expires_on).days


@dataclass(frozen=True, slots=True)
class TrainingExpiredBeforeCompletionReport:
    """Every such course."""

    rows: tuple[TrainingExpiredBeforeCompletion, ...]

    @property
    def courses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def training_expired_before_completion(
    database: Database, *, start: date, end: date
) -> TrainingExpiredBeforeCompletionReport:
    """Which courses ran out before they were completed."""
    rows = [
        TrainingExpiredBeforeCompletion(
            training_id=str(row["training_id"]),
            carer_reference=str(row["carer_reference"]),
            course=str(row["course"]),
            completed_on=date.fromisoformat(str(row["completed_on"])),
            expires_on=date.fromisoformat(str(row["expires_on"])),
        )
        for row in training_store.expired_before_completion(database, start=start, end=end)
    ]
    return TrainingExpiredBeforeCompletionReport(rows=tuple(rows))
