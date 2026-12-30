"""The incident actions marked done before the incident happened.

An action is the thing the agency did about an incident, so it cannot be done before the incident
existed. One marked done earlier is a date keyed in the wrong box: the safeguarding trail shows work
completed before there was anything to act on.

An action counts when it was marked done in the window and that day is before the incident's day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import incidents as incident_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ActionDoneBeforeIncident:
    """One action marked done before the incident it answers."""

    action_id: str
    incident_id: str
    client_reference: str
    occurred_on: date
    done_on: date
    owner: str

    @property
    def days_early(self) -> int:
        return (self.occurred_on - self.done_on).days


@dataclass(frozen=True, slots=True)
class ActionDoneBeforeIncidentReport:
    """Every such action."""

    rows: tuple[ActionDoneBeforeIncident, ...]

    @property
    def actions(self) -> int:
        return len(self.rows)

    @property
    def owners(self) -> int:
        return len({row.owner for row in self.rows})


def incident_action_done_before_incident(
    database: Database, *, start: date, end: date
) -> ActionDoneBeforeIncidentReport:
    """Which actions were marked done before their incident."""
    rows = [
        ActionDoneBeforeIncident(
            action_id=str(row["action_id"]),
            incident_id=str(row["incident_id"]),
            client_reference=str(row["client_reference"]),
            occurred_on=date.fromisoformat(str(row["occurred_on"])),
            done_on=date.fromisoformat(str(row["done_on"])),
            owner=str(row["owner"]),
        )
        for row in incident_store.actions_done_before_the_incident(database, start=start, end=end)
    ]
    return ActionDoneBeforeIncidentReport(rows=tuple(rows))
