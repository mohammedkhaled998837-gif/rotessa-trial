"""The incidents closed with no day they were closed on.

An incident is closed when the agency has done what it said it would. The day it closed is what the
funder's notification and the follow-up review are counted from, so a closed incident with no such
day reads as finished while nothing dates the finish.

An incident counts when it occurred in the window, its state is closed, and its closing day is
missing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import incidents as incident_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class IncidentClosedWithoutDate:
    """One closed incident with nothing dating the close."""

    incident_id: str
    client_reference: str
    occurred_on: date
    severity: str


@dataclass(frozen=True, slots=True)
class IncidentClosedNoDate:
    """Every such incident, by the day it happened."""

    rows: tuple[IncidentClosedWithoutDate, ...]

    @property
    def incidents(self) -> int:
        return len(self.rows)


def incident_closed_no_date(database: Database, *, start: date, end: date) -> IncidentClosedNoDate:
    """Which closed incidents have no closing day."""
    rows = [
        IncidentClosedWithoutDate(
            incident_id=str(row["incident_id"]),
            client_reference=str(row["client"]),
            occurred_on=date.fromisoformat(str(row["occurred_on"])),
            severity=str(row["severity"]),
        )
        for row in incident_store.closed_without_a_date(database, start=start, end=end)
    ]
    return IncidentClosedNoDate(rows=tuple(rows))
