"""The visits whose time no longer matches the plan line they came from.

A visit generated from a plan line carries that line's window and length. When the rota moves
the visit, the plan still says the original: the client is told one time, the carer is sent at
another, and the invoice is described by the plan. The move is often right and the plan is stale,
which is why the report lists both sides rather than calling the visit wrong.

A visit counts when it falls in the window, is not cancelled, and its start, end or length differs
from its plan line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitMovedFromPlan:
    """One visit that no longer matches its plan line."""

    visit_id: str
    client_reference: str
    visit_date: date
    start_minute: int
    end_minute: int
    minutes: int
    planned_start: int
    planned_end: int
    planned_minutes: int


@dataclass(frozen=True, slots=True)
class VisitMovedFromPlanReport:
    """Every such visit, the earliest first."""

    rows: tuple[VisitMovedFromPlan, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes_moved(self) -> int:
        return sum(row.minutes - row.planned_minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_moved_from_plan(
    database: Database, *, start: date, end: date
) -> VisitMovedFromPlanReport:
    """Which visits in the window were moved away from their plan line."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        VisitMovedFromPlan(
            visit_id=str(row["visit_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            start_minute=int(str(row["start_minute"])),
            end_minute=int(str(row["end_minute"])),
            minutes=int(str(row["minutes"])),
            planned_start=int(str(row["planned_start"])),
            planned_end=int(str(row["planned_end"])),
            planned_minutes=int(str(row["planned_minutes"])),
        )
        for row in visit_store.moved_from_the_plan_line(database, start=start, end=end)
    ]
    return VisitMovedFromPlanReport(rows=tuple(rows))
