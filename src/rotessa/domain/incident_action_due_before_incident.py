"""The incident actions due on a day before the incident happened.

An action is the thing the agency said it would do about an incident, so its day comes after the
incident. One due before it is a date keyed in the wrong box: the action reads as overdue or done
before there was anything to act on, and the safeguarding trail shows work done out of order.

An action counts when it falls due in the window and its day is before the day the incident
happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import incidents as incident_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ActionDueBeforeIncident:
    """One promised action due before the incident it belongs to."""

    action_id: str
    incident_id: str
    client_reference: str
    occurred_on: date
    due_on: date
    owner: str

    @property
    def days_early(self) -> int:
        return (self.occurred_on - self.due_on).days


@dataclass(frozen=True, slots=True)
class ActionDueBeforeIncidentReport:
    """Every such action."""

    rows: tuple[ActionDueBeforeIncident, ...]

    @property
    def actions(self) -> int:
        return len(self.rows)

    @property
    def owners(self) -> int:
        return len({row.owner for row in self.rows})


def incident_action_due_before_incident(
    database: Database, *, start: date, end: date
) -> ActionDueBeforeIncidentReport:
    """Which actions fall due before their incident happened."""
    rows = [
        ActionDueBeforeIncident(
            action_id=str(row["action_id"]),
            incident_id=str(row["incident_id"]),
            client_reference=str(row["client_reference"]),
            occurred_on=date.fromisoformat(str(row["occurred_on"])),
            due_on=date.fromisoformat(str(row["due_on"])),
            owner=str(row["owner"]),
        )
        for row in incident_store.actions_due_before_the_incident(database, start=start, end=end)
    ]
    return ActionDueBeforeIncidentReport(rows=tuple(rows))
