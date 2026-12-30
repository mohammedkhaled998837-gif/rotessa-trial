"""What a carer saw on a visit.

The visit record answers whether care happened and for how long. This answers
what it was like, and it is the part of the record a concern is found in. Two
rules follow from that. A note can only be written about a visit that has
started, because a note is a report of care delivered rather than a plan for
it. And a note is never edited: a correction is another note, so the record
keeps what was first said.
"""

from __future__ import annotations

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.text import require_text
from rotessa.errors import RuleError
from rotessa.ids import new_id
from rotessa.specs.enums import VisitState
from rotessa.store import notes as note_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import VisitNote

MAX_NOTE_CHARS = 2_000
_NOTEABLE = (VisitState.IN_PROGRESS, VisitState.COMPLETED, VisitState.MISSED)


def add(database: Database, clock: Clock, *, visit_id: str, text: str, actor: str) -> VisitNote:
    """Attach one note to a visit that has already happened or is under way."""
    visit = visit_store.get(database, visit_id)
    cleaned = require_text(
        text,
        subject="note",
        maximum=MAX_NOTE_CHARS,
        empty_message="a visit note needs something written in it",
    )
    if visit.state not in _NOTEABLE:
        raise RuleError(
            "that visit has not started yet",
            hint="start the visit first; a note reports care that happened",
            context={"visit_id": visit.id, "state": str(visit.state)},
        )
    note = VisitNote(
        id=new_id("vnt", instant=clock.now()),
        visit_id=visit.id,
        note=cleaned,
        recorded_at=clock.now(),
        recorded_by=actor,
    )
    with database.transaction():
        note_store.insert(database, note)
        journal(
            database,
            clock,
            actor,
            action="visit.note",
            entity="visit",
            entity_id=visit.id,
            detail={"date": visit.visit_date.isoformat(), "length": str(len(cleaned))},
        )
    return note


def for_visit(database: Database, visit_id: str) -> list[VisitNote]:
    """Every note on one visit, oldest first."""
    visit_store.get(database, visit_id)
    return note_store.for_visit(database, visit_id)
