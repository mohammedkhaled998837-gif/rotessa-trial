"""Which promised incident actions are past their due day, and who owns them.

The safeguarding actions report counts how many were done late and how many are outstanding. Neither
names the action or the person who owns it: an outstanding action four months past its day is a line
an inspector reads out, and an owner with three of them is a conversation to have.

An action is overdue when it has no done date and its due day is before the day the report is run.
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
class OverdueAction:
    """One action nobody has done."""

    action_id: str
    incident_id: str
    client_reference: str
    owner: str
    due_on: date
    overdue_days: int


@dataclass(frozen=True, slots=True)
class ActionOverdue:
    """Every overdue action, the longest overdue first."""

    as_of: date
    rows: tuple[OverdueAction, ...]

    @property
    def actions(self) -> int:
        return len(self.rows)

    @property
    def owners(self) -> int:
        return len({row.owner for row in self.rows})

    @property
    def oldest_days(self) -> int:
        return max((row.overdue_days for row in self.rows), default=0)


def action_overdue(database: Database, *, as_of: date, lookback_days: int = 1095) -> ActionOverdue:
    """Which promised actions are past their due day as of a day."""
    incidents: Sequence[Incident] = incident_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    rows: list[OverdueAction] = []
    for incident in incidents:
        reference = client_store.get_client(database, incident.client_id).reference
        for action in incident_store.actions_for(database, incident.id):
            if action.done_on is not None or action.due_on >= as_of:
                continue
            rows.append(
                OverdueAction(
                    action_id=action.id,
                    incident_id=incident.id,
                    client_reference=reference,
                    owner=action.owner,
                    due_on=action.due_on,
                    overdue_days=(as_of - action.due_on).days,
                )
            )
    rows.sort(key=lambda row: (-row.overdue_days, row.action_id))
    return ActionOverdue(as_of=as_of, rows=tuple(rows))
