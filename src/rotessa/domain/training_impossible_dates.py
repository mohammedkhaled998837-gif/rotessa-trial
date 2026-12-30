"""The training records whose own dates cannot be true.

A certificate is earned on a day and expires after it. One dated ahead of today was booked in as
if it had already happened, and one that expires on or before the day it was earned is a typo in one
of the two boxes. Either way the due and lapsed reports read it as cover, so a carer shows as
trained on a course nobody has taken yet.

A record counts when its completion date is after the day asked for, or its expiry is on or before
the day it was completed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import coerce
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ImpossibleTrainingDate:
    """One certificate whose dates cannot both be right."""

    training_id: str
    carer_reference: str
    course: str
    completed_on: date
    expires_on: date | None

    @property
    def what_is_wrong(self) -> str:
        """Which of the two boxes is impossible, in words."""
        if self.expires_on is not None and self.expires_on <= self.completed_on:
            return "expires on or before the day it was earned"
        return "dated after today"


@dataclass(frozen=True, slots=True)
class TrainingImpossibleDates:
    """Every such record, the earliest first."""

    rows: tuple[ImpossibleTrainingDate, ...]
    as_of: date

    @property
    def records(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def training_impossible_dates(database: Database, *, as_of: date) -> TrainingImpossibleDates:
    """Which certificates carry a date that cannot be true, read as of a day."""
    rows = [
        ImpossibleTrainingDate(
            training_id=str(row["training_id"]),
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            course=str(row["course"]),
            completed_on=coerce.day(str(row["completed_on"]), column="trainings.completed_on"),
            expires_on=None
            if row["expires_on"] is None
            else coerce.day(str(row["expires_on"]), column="trainings.expires_on"),
        )
        for row in training_store.impossible_dates(database, as_of=as_of)
    ]
    return TrainingImpossibleDates(rows=tuple(rows), as_of=as_of)
