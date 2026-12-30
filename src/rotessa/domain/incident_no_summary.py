"""The incidents that say nothing about what happened.

An incident record is read months later by somebody who was not there: the safeguarding lead, the
funder, an inspector. The summary is the sentence that tells them what happened. The field is free
text, so an incident can be logged with a category, a severity and a date and nothing else, which
leaves a high-severity entry nobody can act on.

An incident counts when it happened in the window and its summary is blank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class IncidentWithoutSummary:
    """One incident with nothing written about what happened."""

    incident_id: str
    client_reference: str
    occurred_on: date
    category: str
    severity: str
    state: str


@dataclass(frozen=True, slots=True)
class IncidentNoSummary:
    """Every such incident, the earliest first."""

    rows: tuple[IncidentWithoutSummary, ...]
    recorded: int

    @property
    def incidents(self) -> int:
        return len(self.rows)

    @property
    def high(self) -> int:
        return sum(1 for row in self.rows if row.severity == "high")


def incident_no_summary(database: Database, *, start: date, end: date) -> IncidentNoSummary:
    """Which incidents in the window say nothing about what happened."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    recorded = 0
    rows: list[IncidentWithoutSummary] = []
    for incident in incident_store.between(database, start=start, end=end):
        recorded += 1
        if (incident.summary or "").strip():
            continue
        rows.append(
            IncidentWithoutSummary(
                incident_id=incident.id,
                client_reference=client_store.get_client(database, incident.client_id).reference,
                occurred_on=incident.occurred_on,
                category=str(incident.category),
                severity=str(incident.severity),
                state=str(incident.state),
            )
        )
    rows.sort(key=lambda row: (row.occurred_on, row.client_reference, row.incident_id))
    return IncidentNoSummary(rows=tuple(rows), recorded=recorded)
