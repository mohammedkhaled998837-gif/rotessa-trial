"""The visits that were delivered without a plan line behind them.

The unbilled care report counts the minutes nobody invoiced. It cannot see the visit that has
no plan line at all: nobody agreed to it, so there is no funded minutes figure to measure it
against, and it reads as ordinary care in every report that counts visits.

A visit counts when it happened in the window and carries no plan line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnplannedVisit:
    """One visit nobody planned."""

    visit_id: str
    client_reference: str
    visit_date: date
    window: str
    minutes: int
    state: str


@dataclass(frozen=True, slots=True)
class VisitNoPlan:
    """Every visit without a plan line, the earliest first."""

    rows: tuple[UnplannedVisit, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)


def visit_no_plan(database: Database, *, start: date, end: date) -> VisitNoPlan:
    """Which visits in the window have no plan line."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    references: dict[str, str] = {}
    rows: list[UnplannedVisit] = []
    for visit in visit_store.between(database, start=start, end=end):
        if visit.plan_visit_id is not None:
            continue
        if visit.state is VisitState.CANCELLED:
            continue
        if visit.client_id not in references:
            references[visit.client_id] = client_store.get_client(
                database, visit.client_id
            ).reference
        rows.append(
            UnplannedVisit(
                visit_id=visit.id,
                client_reference=references[visit.client_id],
                visit_date=visit.visit_date,
                window=visit.window,
                minutes=visit.duration_minutes,
                state=str(visit.state),
            )
        )
    rows.sort(key=lambda row: (row.visit_date, row.client_reference, row.visit_id))
    return VisitNoPlan(rows=tuple(rows))
