"""Which active carers have no supervision on record at all.

The supervision gap report measures the waits between supervisions and the overdue report names the
carers past their next one. Neither finds the carer who has never been seen: a carer with no
supervision on record is not overdue, because nothing was ever due.

A carer counts when they are active on the books and no supervision in the last two years names
them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision


@dataclass(frozen=True, slots=True)
class UnseenCarer:
    """One active carer nobody has supervised."""

    carer_reference: str


@dataclass(frozen=True, slots=True)
class SupervisionNever:
    """The active carers with no supervision, and how many are on the books."""

    as_of: date
    carers_on_books: int
    rows: tuple[UnseenCarer, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the active carers nobody has seen."""
        if self.carers_on_books == 0:
            return None
        return self.carers / self.carers_on_books


def supervision_never(
    database: Database, *, as_of: date, lookback_days: int = 730
) -> SupervisionNever:
    """Which active carers have no supervision on record as of a day."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    records: Sequence[Supervision] = supervision_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )
    seen = {record.carer_id for record in records}

    rows = [
        UnseenCarer(carer_reference=carer.reference) for carer in active if carer.id not in seen
    ]
    rows.sort(key=lambda row: row.carer_reference)
    return SupervisionNever(as_of=as_of, carers_on_books=len(active), rows=tuple(rows))
