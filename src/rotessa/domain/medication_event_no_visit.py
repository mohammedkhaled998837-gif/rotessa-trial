"""The doses recorded with no visit behind them.

A dose is given during a visit, and the visit is who was there, when, and what the carer saw. A dose
recorded with no visit on it says medicine was given and gives nobody to ask about it: the record
cannot be checked against the rota, and the visit it happened in cannot be found. On a medicines
audit that is the first thing that gets pulled.

A dose counts when it was due in the window and carries no visit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import medication as medication_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DoseWithoutVisit:
    """One recorded dose with no visit behind it."""

    event_id: str
    client_reference: str
    medicine: str
    due_on: date
    outcome: str
    recorded_by: str


@dataclass(frozen=True, slots=True)
class MedicationEventNoVisit:
    """Every such dose, the earliest first."""

    rows: tuple[DoseWithoutVisit, ...]

    @property
    def doses(self) -> int:
        return len(self.rows)

    @property
    def given(self) -> int:
        return sum(1 for row in self.rows if row.outcome == "given")

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_event_no_visit(
    database: Database, *, start: date, end: date
) -> MedicationEventNoVisit:
    """Which doses in the window carry no visit."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        DoseWithoutVisit(
            event_id=str(row["event_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            medicine=str(row["medicine"]),
            due_on=coerce.day(str(row["due_on"]), column="medication_events.due_on"),
            outcome=str(row["outcome"]),
            recorded_by=str(row["recorded_by"]),
        )
        for row in medication_store.events_without_visit(database, start=start, end=end)
    ]
    return MedicationEventNoVisit(rows=tuple(rows))
