"""Which carers are past their next supervision, and by how many days.

The supervision gap report says how long the team went between supervisions and the due list shows
who is next. Neither names the carer waiting longest: one carer three months past a one-to-one is a
conversation to have this week, and a count of overdue carers does not say which.

Each carer is read against the day their last supervision said the next was due, taken from the
latest record, so a carer seen since is not counted for the gap before it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision


@dataclass(frozen=True, slots=True)
class OverdueCarer:
    """One carer past the day their next supervision was due."""

    carer_reference: str
    last_held_on: date
    next_due_on: date
    overdue_days: int


@dataclass(frozen=True, slots=True)
class SupervisionOverdue:
    """Every carer past their next supervision, the longest wait first."""

    as_of: date
    rows: tuple[OverdueCarer, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def longest_days(self) -> int:
        return max((row.overdue_days for row in self.rows), default=0)


def supervision_overdue(
    database: Database, *, as_of: date, lookback_days: int = 730
) -> SupervisionOverdue:
    """Which carers are past their next supervision as of a day."""
    records: Sequence[Supervision] = supervision_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    latest: dict[str, Supervision] = {}
    for record in records:
        held = latest.get(record.carer_id)
        if held is None or record.held_on > held.held_on:
            latest[record.carer_id] = record

    rows: list[OverdueCarer] = []
    for carer_id, record in latest.items():
        if record.next_due_on >= as_of:
            continue
        rows.append(
            OverdueCarer(
                carer_reference=_reference(database, carer_id),
                last_held_on=record.held_on,
                next_due_on=record.next_due_on,
                overdue_days=(as_of - record.next_due_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.overdue_days, row.carer_reference))
    return SupervisionOverdue(as_of=as_of, rows=tuple(rows))


def _reference(database: Database, carer_id: str) -> str:
    """The carer's reference, as the rest of the desk reads them."""
    return carer_store.get(database, carer_id).reference
