"""The visit notes written before the visit they belong to had started.

A note is the record of what happened on a call, so it is written after the call began. One written
before the carer arrived is a note keyed against the wrong visit, or a record written from the rota
rather than from the visit, and the care file then says the carer saw something they could not have
seen yet.

A note counts when its visit falls in the window, the visit has a start, and the note was recorded
before that start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rotessa.store import notes as note_store
from rotessa.store.coerce import instant
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class NoteBeforeVisit:
    """One note recorded before its visit started."""

    note_id: str
    visit_id: str
    client_reference: str
    visit_date: date
    recorded_at: datetime
    started_at: datetime

    @property
    def minutes_early(self) -> int:
        return int((self.started_at - self.recorded_at).total_seconds() // 60)


@dataclass(frozen=True, slots=True)
class NoteBeforeVisitReport:
    """Every such note."""

    rows: tuple[NoteBeforeVisit, ...]

    @property
    def notes(self) -> int:
        return len(self.rows)

    @property
    def visits(self) -> int:
        return len({row.visit_id for row in self.rows})


def visit_note_before_visit(database: Database, *, start: date, end: date) -> NoteBeforeVisitReport:
    """Which notes were written before their visit started."""
    rows = [
        NoteBeforeVisit(
            note_id=str(row["note_id"]),
            visit_id=str(row["visit_id"]),
            client_reference=str(row["client_reference"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            recorded_at=instant(row["recorded_at"], column="recorded_at"),
            started_at=instant(row["started_at"], column="started_at"),
        )
        for row in note_store.recorded_before_the_visit(database, start=start, end=end)
    ]
    return NoteBeforeVisitReport(rows=tuple(rows))
