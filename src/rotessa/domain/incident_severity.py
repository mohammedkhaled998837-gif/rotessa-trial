"""How serious the month's incidents were, and what share of them was high.

The incident list shows what happened and the incident state counts show what is still open.
Neither says how serious the month was: twenty slips and twenty safeguarding concerns are the same
count and a different inspection, and a month whose share of high incidents doubled is the one to
look at.

An incident is read against the month it happened in, and the share is of that month's incidents,
so a busy month is not read as a worse one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident


@dataclass(frozen=True, slots=True)
class SeverityMonth:
    """One month of incidents by how serious they were."""

    month_start: date
    incidents: int
    high: int
    medium: int
    low: int
    clients: int

    @property
    def high_share(self) -> float | None:
        """The share of the month's incidents that were high."""
        if self.incidents == 0:
            return None
        return self.high / self.incidents


@dataclass(frozen=True, slots=True)
class IncidentSeverityMix:
    """The months of the window."""

    months: tuple[SeverityMonth, ...]

    @property
    def high(self) -> int:
        return sum(month.high for month in self.months)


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


def incident_severity(database: Database, *, start: date, end: date) -> IncidentSeverityMix:
    """How serious each month's incidents were."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[Incident] = incident_store.between(database, start=start, end=end)

    months: list[SeverityMonth] = []
    for month in _span(start, end):
        in_month = [record for record in records if _month_start(record.occurred_on) == month]
        months.append(
            SeverityMonth(
                month_start=month,
                incidents=len(in_month),
                high=sum(1 for r in in_month if r.severity is IncidentSeverity.HIGH),
                medium=sum(1 for r in in_month if r.severity is IncidentSeverity.MEDIUM),
                low=sum(1 for r in in_month if r.severity is IncidentSeverity.LOW),
                clients=len({r.client_id for r in in_month}),
            )
        )
    return IncidentSeverityMix(months=tuple(months))
