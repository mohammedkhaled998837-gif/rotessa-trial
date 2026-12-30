"""Who is carrying the open incident actions, and how late their oldest is.

The safeguarding actions report counts what was promised and the action overdue report names each
late one. Neither says who is behind: an owner with six outstanding actions is a manager with no
time to manage, and six spread across six people is a fortnight of work.

An action is open when it has no done date as of the day the report is run, and it counts against
its owner whether or not its day has passed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident


@dataclass(frozen=True, slots=True)
class OwnerLoad:
    """One owner and the actions they still owe."""

    owner: str
    open_actions: int
    overdue: int
    oldest_days_late: int


@dataclass(frozen=True, slots=True)
class ActionOwnerLoad:
    """Every owner with something open, the most open first."""

    as_of: date
    rows: tuple[OwnerLoad, ...]

    @property
    def open_actions(self) -> int:
        return sum(row.open_actions for row in self.rows)

    @property
    def owners(self) -> int:
        return len(self.rows)


def action_owner_load(
    database: Database, *, as_of: date, lookback_days: int = 1095
) -> ActionOwnerLoad:
    """How much open action each owner is carrying as of a day."""
    incidents: Sequence[Incident] = incident_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    open_counts: dict[str, int] = {}
    overdue: dict[str, int] = {}
    oldest: dict[str, int] = {}
    for incident in incidents:
        for action in incident_store.actions_for(database, incident.id):
            if action.done_on is not None:
                continue
            open_counts[action.owner] = open_counts.get(action.owner, 0) + 1
            if action.due_on >= as_of:
                continue
            late = (as_of - action.due_on).days
            overdue[action.owner] = overdue.get(action.owner, 0) + 1
            oldest[action.owner] = max(oldest.get(action.owner, 0), late)

    rows = [
        OwnerLoad(
            owner=owner,
            open_actions=count,
            overdue=overdue.get(owner, 0),
            oldest_days_late=oldest.get(owner, 0),
        )
        for owner, count in open_counts.items()
    ]
    rows.sort(key=lambda row: (-row.open_actions, row.owner))
    return ActionOwnerLoad(as_of=as_of, rows=tuple(rows))
