"""The standing visits that say nothing about what they are for.

A care plan is a list of visits, and each visit carries the task: personal care, medication, a
meal. The task is what the rota hands the carer, what the invoice line is described by and what an
inspection reads to know the care was agreed. A plan line with no task is a visit somebody is sent
to without being told what to do.

A line counts when it belongs to the active plan and its task is blank.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.domain.carers import WEEKDAY_NAMES
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanVisitWithoutTask:
    """One active plan line with no task on it."""

    client_reference: str
    plan_version: int
    weekday: str
    start_minute: int
    minutes: int


@dataclass(frozen=True, slots=True)
class PlanVisitNoTask:
    """Every such line, by client."""

    rows: tuple[PlanVisitWithoutTask, ...]
    active_lines: int

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)


def plan_visit_no_task(database: Database) -> PlanVisitNoTask:
    """Which active plan lines carry no task."""
    active_lines = len(plan_store.active_plan_lines(database))
    rows: list[PlanVisitWithoutTask] = []
    for row in plan_store.visits_without_a_task(database):
        client = client_store.get_client(database, str(row["client"]))
        weekday = int(str(row["weekday"]))
        rows.append(
            PlanVisitWithoutTask(
                client_reference=client.reference,
                plan_version=int(str(row["version"])),
                weekday=WEEKDAY_NAMES[weekday],
                start_minute=int(str(row["start_minute"])),
                minutes=int(str(row["minutes"])),
            )
        )
    rows.sort(key=lambda row: (row.client_reference, row.weekday, row.start_minute))
    return PlanVisitNoTask(rows=tuple(rows), active_lines=active_lines)
