"""The medication events dated after the medicine ended.

A medicine runs until the day it ends. A round dated after that asks a carer to give something the
prescriber has already stopped, and the medicine report counts a dose that should never have been on
the sheet.

An event counts when it falls due in the window and its day is after the day the medicine ends.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import medication as medication_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class EventAfterMedicineEnd:
    """One round recorded for a medicine that had already stopped."""

    event_id: str
    medication_id: str
    name: str
    client_reference: str
    due_on: date
    ends_on: date

    @property
    def days_late(self) -> int:
        return (self.due_on - self.ends_on).days


@dataclass(frozen=True, slots=True)
class EventAfterMedicineEndReport:
    """Every such event."""

    rows: tuple[EventAfterMedicineEnd, ...]

    @property
    def events(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_event_after_end(
    database: Database, *, start: date, end: date
) -> EventAfterMedicineEndReport:
    """Which rounds are dated after the medicine ended."""
    rows = [
        EventAfterMedicineEnd(
            event_id=str(row["event_id"]),
            medication_id=str(row["medication_id"]),
            name=str(row["name"]),
            client_reference=str(row["client_reference"]),
            due_on=date.fromisoformat(str(row["due_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
        )
        for row in medication_store.events_after_the_medicine_ended(database, start=start, end=end)
    ]
    return EventAfterMedicineEndReport(rows=tuple(rows))
