"""Which active carers have no training on record at all.

The training expiry report counts renewals and the missing report asks after one course. A carer
with nothing on the training record is a different problem: they read as complete in every
per-course check, and no report asks the other way round.

A carer counts when they are active on the books and the training record holds nothing for them.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UntrainedCarer:
    """One active carer with nothing on the training record."""

    carer_reference: str


@dataclass(frozen=True, slots=True)
class TrainingNone:
    """The active carers with no training, and how many are on the books."""

    carers_on_books: int
    rows: tuple[UntrainedCarer, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the active carers with nothing on record."""
        if self.carers_on_books == 0:
            return None
        return self.carers / self.carers_on_books


def training_none(database: Database) -> TrainingNone:
    """Which active carers have no training on record."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)

    rows: list[UntrainedCarer] = []
    for carer in active:
        if training_store.for_carer(database, carer.id):
            continue
        rows.append(UntrainedCarer(carer_reference=carer.reference))
    rows.sort(key=lambda row: row.carer_reference)
    return TrainingNone(carers_on_books=len(active), rows=tuple(rows))
