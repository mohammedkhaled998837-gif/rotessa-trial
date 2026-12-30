"""Which clients had doses due that nobody recorded.

The medication gaps report counts the days a client's round went unrecorded and the refusal reports
say what happened to the doses written down. Neither puts the two together per client: a client with
nine doses due and four recorded has five mornings unrecorded, and the total hides which client.

A dose is expected for every day a prescription covers, and recorded when an event exists for that
client on that day. Missing is what is left.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.store import medication as medication_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent


@dataclass(frozen=True, slots=True)
class MissingDoses:
    """One client and the doses nobody wrote down."""

    client_reference: str
    expected: int
    recorded: int

    @property
    def missing(self) -> int:
        return self.expected - self.recorded

    @property
    def share(self) -> float | None:
        """The share of the client's expected doses that has no record."""
        if self.expected == 0:
            return None
        return self.missing / self.expected


@dataclass(frozen=True, slots=True)
class MedicationMissing:
    """Every client with a dose unrecorded, the most missing first."""

    rows: tuple[MissingDoses, ...]

    @property
    def missing(self) -> int:
        return sum(row.missing for row in self.rows)

    @property
    def clients(self) -> int:
        return len(self.rows)


def _days(start: date, end: date) -> list[date]:
    days: list[date] = []
    cursor = start
    while cursor <= end:
        days.append(cursor)
        cursor = cursor + timedelta(days=1)
    return days


def medication_missing(database: Database, *, start: date, end: date) -> MedicationMissing:
    """Which clients had doses due in the window with nothing recorded."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    medications: Sequence[Medication] = medication_store.in_force_between(
        database, start=start, end=end
    )
    events: Sequence[MedicationEvent] = medication_store.events_between(
        database, start=start, end=end
    )

    days = _days(start, end)
    expected: dict[str, int] = {}
    for medication in medications:
        covered = sum(1 for day in days if medication.covers(day))
        if covered:
            expected[medication.client_id] = expected.get(medication.client_id, 0) + covered

    recorded: dict[str, int] = {}
    for event in events:
        recorded[event.client_id] = recorded.get(event.client_id, 0) + 1

    rows: list[MissingDoses] = []
    for client_id, due in expected.items():
        written = recorded.get(client_id, 0)
        if written >= due:
            continue
        rows.append(
            MissingDoses(
                client_reference=client_store.get_client(database, client_id).reference,
                expected=due,
                recorded=written,
            )
        )
    rows.sort(key=lambda row: (-row.missing, row.client_reference))
    return MedicationMissing(rows=tuple(rows))
