"""The visit notes recorded on a visit that was cancelled.

A note is the record of a call that happened. A note on a cancelled visit says the carer was there
on a day the rota says nobody went: the care file contradicts the rota, and either the cancellation
was wrong or the note was keyed against the wrong visit.

A note counts when its visit falls in the window and that visit's state is cancelled.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rotessa.store import notes as note_store
from rotessa.store.coerce import instant
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class NoteOnCancelledVisit:
    """One note written about a visit nobody made."""

    note_id: str
    visit_id: str
    client_reference: str
    visit_date: date
    recorded_at: datetime


@dataclass(frozen=True, slots=True)
class NoteOnCancelledVisitReport:
    """Every such note."""

    rows: tuple[NoteOnCancelledVisit, ...]

    @property
    def notes(self) -> int:
        return len(self.rows)

    @property
    def visits(self) -> int:
        return len({row.visit_id for row in self.rows})


def visit_note_on_cancelled_visit(
    database: Database, *, start: date, end: date
) -> NoteOnCancelledVisitReport:
    """Which notes were written on a cancelled visit."""
    rows = [
        NoteOnCancelledVisit(
            note_id=str(row["note_id"]),
            visit_id=str(row["visit_id"]),
            client_reference=str(row["client_reference"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            recorded_at=instant(row["recorded_at"], column="recorded_at"),
        )
        for row in note_store.on_cancelled_visits(database, start=start, end=end)
    ]
    return NoteOnCancelledVisitReport(rows=tuple(rows))
