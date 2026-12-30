"""The visits on the rota that say nothing about what the carer is there to do.

The task is the line a carer reads on their phone in the morning: personal care, medication, a
meal. It is what the invoice line is described by and what the plan agreed. A visit can be generated
from a plan line with no task, or written straight onto the rota by hand, and it arrives with
nothing on it.

A visit counts when it falls in the window, its task is blank, and it has not been cancelled.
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
class VisitWithoutTask:
    """One rostered visit with nothing written on it."""

    visit_id: str
    client_reference: str
    visit_date: date
    state: str
    minutes: int


@dataclass(frozen=True, slots=True)
class VisitNoTask:
    """Every such visit, the earliest first."""

    rows: tuple[VisitWithoutTask, ...]
    rostered: int

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)


def visit_no_task(database: Database, *, start: date, end: date) -> VisitNoTask:
    """Which visits in the window carry no task."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rostered = 0
    rows: list[VisitWithoutTask] = []
    for visit in visit_store.between(database, start=start, end=end):
        if visit.state == VisitState.CANCELLED:
            continue
        rostered += 1
        if (visit.task or "").strip():
            continue
        rows.append(
            VisitWithoutTask(
                visit_id=visit.id,
                client_reference=client_store.get_client(database, visit.client_id).reference,
                visit_date=visit.visit_date,
                state=str(visit.state),
                minutes=visit.duration_minutes,
            )
        )
    rows.sort(key=lambda row: (row.visit_date, row.client_reference, row.visit_id))
    return VisitNoTask(rows=tuple(rows), rostered=rostered)
