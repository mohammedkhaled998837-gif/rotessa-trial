"""The incidents recorded for clients whose care has ended.

An incident is a record of something that happened during care. When the client has left the books,
the incident still matters: it may be a safeguarding matter that outlives the contract, and it may
also be a record keyed against the wrong client. Either way somebody has to look at it, and the
incident reports are read by date rather than by whose care is still running.

An incident counts when it happened in the window and its client is not active.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class IncidentAfterClientLeft:
    """One incident recorded for a client who is no longer active."""

    incident_id: str
    client_reference: str
    client_status: str
    occurred_on: date
    category: str
    severity: str
    state: str


@dataclass(frozen=True, slots=True)
class IncidentAfterClientLeftReport:
    """Every such incident, the earliest first."""

    rows: tuple[IncidentAfterClientLeft, ...]
    recorded: int

    @property
    def incidents(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def incident_after_client_left(
    database: Database, *, start: date, end: date
) -> IncidentAfterClientLeftReport:
    """Which incidents in the window belong to a client who has left."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    recorded = 0
    rows: list[IncidentAfterClientLeft] = []
    for incident in incident_store.between(database, start=start, end=end):
        recorded += 1
        client = client_store.get_client(database, incident.client_id)
        if client.status == ClientStatus.ACTIVE:
            continue
        rows.append(
            IncidentAfterClientLeft(
                incident_id=incident.id,
                client_reference=client.reference,
                client_status=str(client.status),
                occurred_on=incident.occurred_on,
                category=str(incident.category),
                severity=str(incident.severity),
                state=str(incident.state),
            )
        )
    rows.sort(key=lambda row: (row.occurred_on, row.client_reference))
    return IncidentAfterClientLeftReport(rows=tuple(rows), recorded=recorded)
