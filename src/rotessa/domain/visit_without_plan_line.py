"""The visits delivered to a planned client that no plan line asked for.

A client with an active plan has agreed visits: that weekday, that window, that task. A visit that
carries no plan line is care somebody added by hand. Sometimes that is right, and the plan should
have said so; often it is a workaround that never went back into the plan, and it is invisible to
every report that prices the plan and to the review that decides what the care should be.

A visit counts when it falls in the window, it is not cancelled, it carries no plan line, and the
client has an active plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitWithoutPlanLine:
    """One delivered or rostered visit that no plan line asked for."""

    visit_id: str
    client_reference: str
    visit_date: date
    minutes: int
    task: str
    state: str


@dataclass(frozen=True, slots=True)
class VisitWithoutPlanLineReport:
    """Every such visit, the earliest first."""

    rows: tuple[VisitWithoutPlanLine, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_without_plan_line(
    database: Database, *, start: date, end: date
) -> VisitWithoutPlanLineReport:
    """Which visits to planned clients carry no plan line."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        VisitWithoutPlanLine(
            visit_id=str(row["visit_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            minutes=int(str(row["minutes"])),
            task=str(row["task"]),
            state=str(row["state"]),
        )
        for row in visit_store.unplanned_for_planned_clients(database, start=start, end=end)
    ]
    return VisitWithoutPlanLineReport(rows=tuple(rows))
