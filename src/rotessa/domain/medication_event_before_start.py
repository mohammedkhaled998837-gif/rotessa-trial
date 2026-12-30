"""The medication events dated before the medicine started.

A medicine runs from the day it starts. An event dated before that is a round recorded for a
medicine the client was not on yet: the round sheet asks a carer to give something that is not due,
and the medicine report counts a dose nobody prescribed.

An event counts when it falls due in the window and its day is before the day the medicine starts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import medication as medication_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class EventBeforeMedicineStart:
    """One round recorded for a medicine that had not started."""

    event_id: str
    medication_id: str
    name: str
    client_reference: str
    due_on: date
    starts_on: date

    @property
    def days_early(self) -> int:
        return (self.starts_on - self.due_on).days


@dataclass(frozen=True, slots=True)
class EventBeforeMedicineStartReport:
    """Every such event."""

    rows: tuple[EventBeforeMedicineStart, ...]

    @property
    def events(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_event_before_start(
    database: Database, *, start: date, end: date
) -> EventBeforeMedicineStartReport:
    """Which rounds are dated before the medicine started."""
    rows = [
        EventBeforeMedicineStart(
            event_id=str(row["event_id"]),
            medication_id=str(row["medication_id"]),
            name=str(row["name"]),
            client_reference=str(row["client_reference"]),
            due_on=date.fromisoformat(str(row["due_on"])),
            starts_on=date.fromisoformat(str(row["starts_on"])),
        )
        for row in medication_store.events_before_the_medicine_started(
            database, start=start, end=end
        )
    ]
    return EventBeforeMedicineStartReport(rows=tuple(rows))
