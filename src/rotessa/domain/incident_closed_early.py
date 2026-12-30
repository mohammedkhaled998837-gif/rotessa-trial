"""The incidents closed before they happened.

An incident is closed after it is dealt with, and it is dealt with after it happens. A closure dated
before the incident is a keying slip: the response time reads as negative, the incident counts as
closed while it is still open, and the safeguarding pack shows a case resolved before anybody knew
about it.

An incident counts when it happened in the window and its closure date is before that day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class IncidentClosedEarly:
    """One incident whose closure runs before the event."""

    incident_id: str
    client_reference: str
    occurred_on: date
    closed_on: date
    category: str
    severity: str

    @property
    def days_backwards(self) -> int:
        return (self.occurred_on - self.closed_on).days


@dataclass(frozen=True, slots=True)
class IncidentClosedEarlyReport:
    """Every such incident, the earliest first."""

    rows: tuple[IncidentClosedEarly, ...]
    recorded: int

    @property
    def incidents(self) -> int:
        return len(self.rows)

    @property
    def high(self) -> int:
        return sum(1 for row in self.rows if row.severity == "high")


def incident_closed_early(
    database: Database, *, start: date, end: date
) -> IncidentClosedEarlyReport:
    """Which incidents in the window were closed before they happened."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        IncidentClosedEarly(
            incident_id=str(row["incident_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            occurred_on=date.fromisoformat(str(row["occurred_on"])),
            closed_on=date.fromisoformat(str(row["closed_on"])),
            category=str(row["category"]),
            severity=str(row["severity"]),
        )
        for row in incident_store.closed_before_it_happened(database, start=start, end=end)
    ]
    recorded = len(incident_store.between(database, start=start, end=end))
    return IncidentClosedEarlyReport(rows=tuple(rows), recorded=recorded)
