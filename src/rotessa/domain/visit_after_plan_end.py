"""The visits dated after the client's plan had ended.

The plan is the agreement that says what care the client gets and until when. A visit dated
after it ended is care nobody has agreed to: it goes to a carer, it is delivered, and the funder is
asked to pay for a plan that closed. Sometimes a new plan was written and the visits were never
moved onto it, which is the same problem from the other side.

A visit counts when it falls in the window, it is not cancelled, and its day is after the last
day of a plan for that client.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visit_reports as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitAfterPlanEnd:
    """One visit dated past the plan that covers the client."""

    visit_id: str
    client_reference: str
    visit_date: date
    minutes: int
    plan_version: int
    plan_ends_on: date

    @property
    def days_after(self) -> int:
        return (self.visit_date - self.plan_ends_on).days


@dataclass(frozen=True, slots=True)
class VisitAfterPlanEndReport:
    """Every such visit, the earliest first."""

    rows: tuple[VisitAfterPlanEnd, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_after_plan_end(database: Database, *, start: date, end: date) -> VisitAfterPlanEndReport:
    """Which visits in the window fall after their client's plan ended."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        VisitAfterPlanEnd(
            visit_id=str(row["visit_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            minutes=int(str(row["minutes"])),
            plan_version=int(str(row["version"])),
            plan_ends_on=date.fromisoformat(str(row["plan_ends_on"])),
        )
        for row in visit_store.after_the_plan_ended(database, start=start, end=end)
    ]
    return VisitAfterPlanEndReport(rows=tuple(rows))
