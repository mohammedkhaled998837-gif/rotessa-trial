"""The supervisions whose next session is due before the one recorded.

A supervision sets the day the next one falls due. A record that asks for the next session
before the one it belongs to has happened is a keying slip: the carer shows as overdue the day the
session is logged, the interval report reads a gap that never existed, and the diary is chased for a
meeting nobody owes.

A session counts when it was held in the window and its next due date is before the day it was held.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionNextDueEarly:
    """One session whose next date runs backwards."""

    supervision_id: str
    carer_reference: str
    kind: str
    held_on: date
    next_due_on: date

    @property
    def days_backwards(self) -> int:
        return (self.held_on - self.next_due_on).days


@dataclass(frozen=True, slots=True)
class SupervisionNextDueEarlyReport:
    """Every such session, the earliest first."""

    rows: tuple[SupervisionNextDueEarly, ...]
    held: int

    @property
    def sessions(self) -> int:
        return len(self.rows)


def supervision_next_due_early(
    database: Database, *, start: date, end: date
) -> SupervisionNextDueEarlyReport:
    """Which supervisions in the window ask for the next one too early."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        SupervisionNextDueEarly(
            supervision_id=str(row["supervision_id"]),
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            kind=str(row["kind"]),
            held_on=date.fromisoformat(str(row["held_on"])),
            next_due_on=date.fromisoformat(str(row["next_due_on"])),
        )
        for row in supervision_store.next_due_before_it_was_held(database, start=start, end=end)
    ]
    held = len(supervision_store.between(database, start=start, end=end))
    return SupervisionNextDueEarlyReport(rows=tuple(rows), held=held)
