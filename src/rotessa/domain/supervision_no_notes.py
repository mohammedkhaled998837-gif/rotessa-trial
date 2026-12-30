"""The supervisions recorded with nothing written down.

A supervision row says the conversation happened and when the next one is due. The notes are what
the conversation was about: a worry about a client, a carer's own stress, an agreement to change a
shift. A supervision with no notes is a box ticked, and every report that counts supervisions reads
it as a conversation the agency can point to.

A supervision counts when it happened in the window and its notes are blank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionWithoutNotes:
    """One supervision with nothing written in it."""

    carer_reference: str
    carer_name: str
    kind: str
    held_on: date
    supervisor: str


@dataclass(frozen=True, slots=True)
class SupervisionNoNotes:
    """Every supervision with no notes, the oldest first."""

    rows: tuple[SupervisionWithoutNotes, ...]

    @property
    def supervisions(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def supervision_no_notes(database: Database, *, start: date, end: date) -> SupervisionNoNotes:
    """Which supervisions in the window were recorded with no notes."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[SupervisionWithoutNotes] = []
    for held in supervision_store.between(database, start=start, end=end):
        if held.notes.strip():
            continue
        carer = carer_store.get(database, held.carer_id)
        rows.append(
            SupervisionWithoutNotes(
                carer_reference=carer.reference,
                carer_name=carer.name,
                kind=str(held.kind),
                held_on=held.held_on,
                supervisor=held.supervisor,
            )
        )
    rows.sort(key=lambda row: (row.held_on, row.carer_reference))
    return SupervisionNoNotes(rows=tuple(rows))
