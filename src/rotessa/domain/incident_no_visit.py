"""The incidents that are not tied to a visit.

An incident happens during care: a fall at the morning call, a refusal at bedtime. Linking it
to the visit is what lets the office look at who was there, what the window was and what the carer
wrote. An incident with no visit on it cannot be read against the rota at all.

An incident counts when it happened in the window and carries no visit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class IncidentWithoutVisit:
    """One incident with no visit behind it."""

    incident_id: str
    client_reference: str
    occurred_on: date
    category: str
    severity: str


@dataclass(frozen=True, slots=True)
class IncidentNoVisit:
    """Every unlinked incident, the earliest first."""

    rows: tuple[IncidentWithoutVisit, ...]

    @property
    def incidents(self) -> int:
        return len(self.rows)

    @property
    def high(self) -> int:
        return sum(1 for row in self.rows if row.severity == "high")


def incident_no_visit(database: Database, *, start: date, end: date) -> IncidentNoVisit:
    """Which incidents in the window carry no visit."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[IncidentWithoutVisit] = []
    for incident in incident_store.between(database, start=start, end=end):
        if incident.visit_id is not None:
            continue
        rows.append(
            IncidentWithoutVisit(
                incident_id=incident.id,
                client_reference=client_store.get_client(database, incident.client_id).reference,
                occurred_on=incident.occurred_on,
                category=str(incident.category),
                severity=str(incident.severity),
            )
        )
    rows.sort(key=lambda row: (row.occurred_on, row.client_reference, row.incident_id))
    return IncidentNoVisit(rows=tuple(rows))
