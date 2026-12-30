"""The care plans whose last day comes before their first.

A plan says which days it covers, and every visit is priced against it. A plan whose end is before
its start covers no days at all: the rota cannot put a visit inside it, and the funder is told care
was agreed for a stretch that runs backwards.

A plan counts when it starts in the window, it has an end day, and that day is before its start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanEndsEarly:
    """One plan that ends before it starts."""

    plan_id: str
    client_reference: str
    version: int
    starts_on: date
    ends_on: date

    @property
    def days_short(self) -> int:
        return (self.starts_on - self.ends_on).days


@dataclass(frozen=True, slots=True)
class PlanEndsEarlyReport:
    """Every such plan, by the day it starts."""

    rows: tuple[PlanEndsEarly, ...]

    @property
    def plans(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def plan_ends_early(database: Database, *, start: date, end: date) -> PlanEndsEarlyReport:
    """Which plans end before they start."""
    rows = [
        PlanEndsEarly(
            plan_id=str(row["plan_id"]),
            client_reference=str(row["client_reference"]),
            version=int(row["version"]),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
        )
        for row in plan_store.ending_before_starting(database, start=start, end=end)
    ]
    return PlanEndsEarlyReport(rows=tuple(rows))
