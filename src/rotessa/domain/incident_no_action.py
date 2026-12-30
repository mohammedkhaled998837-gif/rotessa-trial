"""Which incidents were closed off with nothing promised.

The safeguarding actions report counts what was promised and the owner load says who carries it.
Neither sees the incident that carried nothing: one written up and left with no action is a record
saying the agency decided to do nothing, and no action report can count it.

An incident counts when it happened in the window and the action record holds nothing for it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import Incident


@dataclass(frozen=True, slots=True)
class BareIncident:
    """One incident with nothing promised."""

    incident_id: str
    client_reference: str
    occurred_on: date
    category: str
    severity: str


@dataclass(frozen=True, slots=True)
class IncidentNoAction:
    """Every incident with nothing promised, the earliest first."""

    rows: tuple[BareIncident, ...]

    @property
    def incidents(self) -> int:
        return len(self.rows)

    @property
    def high(self) -> int:
        return sum(1 for row in self.rows if row.severity == "high")


def incident_no_action(database: Database, *, start: date, end: date) -> IncidentNoAction:
    """Which incidents in the window carry no action."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    incidents: Sequence[Incident] = incident_store.between(database, start=start, end=end)

    rows: list[BareIncident] = []
    for incident in incidents:
        if incident_store.actions_for(database, incident.id):
            continue
        rows.append(
            BareIncident(
                incident_id=incident.id,
                client_reference=client_store.get_client(database, incident.client_id).reference,
                occurred_on=incident.occurred_on,
                category=str(incident.category),
                severity=str(incident.severity),
            )
        )
    rows.sort(key=lambda row: (row.occurred_on, row.client_reference, row.incident_id))
    return IncidentNoAction(rows=tuple(rows))
