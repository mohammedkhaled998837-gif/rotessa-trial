"""The medicines whose course ends before it starts.

A medicine runs from the day it is prescribed to the day the course ends. One that stops before
it starts covers no days at all, so the round report never asks for it and the gap report never sees
it missing, while the record still reads as a medicine the client is on.

A medicine counts when it carries an end date and that date is before the day it starts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import medication as medication_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MedicationEndingEarly:
    """One medicine that stops before it starts."""

    medication_id: str
    client_reference: str
    name: str
    starts_on: date
    ends_on: date
    status: str

    @property
    def days_backwards(self) -> int:
        return (self.starts_on - self.ends_on).days


@dataclass(frozen=True, slots=True)
class MedicationEndsEarly:
    """Every such medicine, by client."""

    rows: tuple[MedicationEndingEarly, ...]

    @property
    def medicines(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_ends_early(database: Database) -> MedicationEndsEarly:
    """Which medicines stop before they start."""
    rows = [
        MedicationEndingEarly(
            medication_id=str(row["medication_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            name=str(row["name"]),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            status=str(row["status"]),
        )
        for row in medication_store.stopped_before_it_started(database)
    ]
    return MedicationEndsEarly(rows=tuple(rows))
