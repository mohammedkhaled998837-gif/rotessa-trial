"""What the agency said it would do about an incident, and whether it did it on time.

An incident report shows what happened and the incident list shows what is still open. Neither
shows the actions: an agency can close every incident while the actions it promised sit past their
due date, and a month where most actions were done late is the finding a commissioner writes up.

An action counts as late when it was done after the day it was due, and as outstanding when it has
no done date at all. Actions are read against the month their incident happened, so a month's
promises stay together and a late action shows up where it was made.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction


@dataclass(frozen=True, slots=True)
class SafeguardingMonth:
    """One month of incidents and the actions they carried."""

    month_start: date
    incidents: int
    actions: int
    done: int
    late: int
    outstanding: int

    @property
    def on_time(self) -> int:
        return self.done - self.late

    @property
    def on_time_share(self) -> float | None:
        """The share of finished actions that were done by their due day."""
        if self.done == 0:
            return None
        return self.on_time / self.done


@dataclass(frozen=True, slots=True)
class SafeguardingActions:
    """The months of the window and the actions still outstanding across it."""

    months: tuple[SafeguardingMonth, ...]
    outstanding_actions: tuple[IncidentAction, ...]

    @property
    def late(self) -> int:
        return sum(month.late for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def _actions(
    database: Database, incidents: list[Incident]
) -> list[tuple[Incident, IncidentAction]]:
    """Every action of every incident, kept with the incident it belongs to."""
    pairs: list[tuple[Incident, IncidentAction]] = []
    for incident in incidents:
        for action in incident_store.actions_for(database, incident.id):
            pairs.append((incident, action))
    return pairs


def safeguarding_actions(database: Database, *, start: date, end: date) -> SafeguardingActions:
    """How many of each month's promised actions were done, and how many were late."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    incidents = incident_store.between(database, start=start, end=end)
    pairs = _actions(database, incidents)

    months: list[SafeguardingMonth] = []
    for month in _span(start, end):
        in_month = [
            incident for incident in incidents if _month_start(incident.occurred_on) == month
        ]
        carried = [
            action for incident, action in pairs if _month_start(incident.occurred_on) == month
        ]
        done = [action for action in carried if action.done_on is not None]
        late = [
            action
            for action in done
            if action.done_on is not None and action.done_on > action.due_on
        ]
        months.append(
            SafeguardingMonth(
                month_start=month,
                incidents=len(in_month),
                actions=len(carried),
                done=len(done),
                late=len(late),
                outstanding=len(carried) - len(done),
            )
        )

    outstanding = tuple(
        sorted(
            (action for _, action in pairs if action.done_on is None),
            key=lambda action: (action.due_on, action.id),
        )
    )
    return SafeguardingActions(months=tuple(months), outstanding_actions=outstanding)
