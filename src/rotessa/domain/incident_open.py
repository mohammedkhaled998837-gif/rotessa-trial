"""Which incidents are still open, and how long they have been open.

The incident list shows what was written down and the severity report says how serious the months
were. Neither names the incident nobody closed: an open safeguarding concern from four months ago is
the first thing an inspection asks for, and a count of open incidents does not say which.

An incident counts as open when it has no closing date on or before the day the report is run, and
the wait runs from the day it happened.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import Incident


@dataclass(frozen=True, slots=True)
class OpenIncident:
    """One incident nobody has closed."""

    incident_id: str
    client_reference: str
    occurred_on: date
    category: str
    severity: str
    open_days: int


@dataclass(frozen=True, slots=True)
class IncidentOpen:
    """Every open incident, the oldest first."""

    as_of: date
    rows: tuple[OpenIncident, ...]

    @property
    def incidents(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})

    @property
    def oldest_days(self) -> int:
        return max((row.open_days for row in self.rows), default=0)

    @property
    def high(self) -> int:
        return sum(1 for row in self.rows if row.severity == "high")


def incident_open(database: Database, *, as_of: date, lookback_days: int = 1095) -> IncidentOpen:
    """Which incidents are still open as of a day."""
    records: Sequence[Incident] = incident_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    rows: list[OpenIncident] = []
    for incident in records:
        if incident.closed_on is not None:
            continue
        rows.append(
            OpenIncident(
                incident_id=incident.id,
                client_reference=client_store.get_client(database, incident.client_id).reference,
                occurred_on=incident.occurred_on,
                category=str(incident.category),
                severity=str(incident.severity),
                open_days=(as_of - incident.occurred_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.open_days, row.client_reference, row.incident_id))
    return IncidentOpen(as_of=as_of, rows=tuple(rows))
