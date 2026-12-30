"""The supervisions recorded for carers who have left.

A supervision is a conversation with a carer on the books. When the carer has left, the session may
be a record of their last week that nobody wrote up at the time, and it may also be a date keyed
wrong. Either way the supervision reports count it as support delivered, and the number of sessions
per carer for the year is read against a roster they are no longer on.

A session counts when it was held in the window and its carer is not active.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionAfterCarerLeft:
    """One session recorded for a carer who has left."""

    supervision_id: str
    carer_reference: str
    carer_status: str
    held_on: date
    kind: str
    supervisor: str


@dataclass(frozen=True, slots=True)
class SupervisionAfterCarerLeftReport:
    """Every such session, the earliest first."""

    rows: tuple[SupervisionAfterCarerLeft, ...]
    held: int

    @property
    def sessions(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def supervision_after_carer_left(
    database: Database, *, start: date, end: date
) -> SupervisionAfterCarerLeftReport:
    """Which supervisions in the window belong to a carer who has left."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    held = 0
    rows: list[SupervisionAfterCarerLeft] = []
    for session in supervision_store.between(database, start=start, end=end):
        held += 1
        carer = carer_store.get(database, session.carer_id)
        if carer.status == CarerStatus.ACTIVE:
            continue
        rows.append(
            SupervisionAfterCarerLeft(
                supervision_id=session.id,
                carer_reference=carer.reference,
                carer_status=str(carer.status),
                held_on=session.held_on,
                kind=str(session.kind),
                supervisor=session.supervisor,
            )
        )
    rows.sort(key=lambda row: (row.held_on, row.carer_reference))
    return SupervisionAfterCarerLeftReport(rows=tuple(rows), held=held)
