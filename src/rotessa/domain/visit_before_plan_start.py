"""The visits dated before the client's plan began.

The plan is what agrees the care, and its first day is the first day the agency is covered. A
visit before it is care nobody agreed to: the carer is paid for it, and the funder is asked to pay
for days their plan had not started.

A visit counts when it falls in the window, it is not cancelled, and its day is before the first day
of any plan for that client.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import visit_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitBeforePlanStart:
    """One visit dated before the plan began."""

    visit_id: str
    client_reference: str
    visit_date: date
    plan_starts_on: date
    minutes: int

    @property
    def days_early(self) -> int:
        return (self.plan_starts_on - self.visit_date).days


@dataclass(frozen=True, slots=True)
class VisitBeforePlanStartReport:
    """Every such visit, by day."""

    rows: tuple[VisitBeforePlanStart, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_before_plan_start(
    database: Database, *, start: date, end: date
) -> VisitBeforePlanStartReport:
    """Which visits are dated before the plan began."""
    rows = [
        VisitBeforePlanStart(
            visit_id=str(row["visit_id"]),
            client_reference=str(row["client_reference"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            plan_starts_on=date.fromisoformat(str(row["plan_starts_on"])),
            minutes=int(row["minutes"]),
        )
        for row in visit_reports.before_the_plan_started(database, start=start, end=end)
    ]
    return VisitBeforePlanStartReport(rows=tuple(rows))
