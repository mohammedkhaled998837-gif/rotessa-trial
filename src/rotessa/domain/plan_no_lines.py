"""The care plans that generate no visits.

A plan is what the rota is written from: each line is a weekly visit the client is entitled to. A
plan with no lines is a document that agrees to nothing, so the client has a plan on file, the plan
reports count them, and no visit is ever generated from it.

A plan counts when it is active and holds no visit lines.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import PlanState
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanWithoutLines:
    """One active plan that generates nothing."""

    plan_id: str
    client_reference: str
    client_name: str
    starts_on: date
    version: int


@dataclass(frozen=True, slots=True)
class PlanNoLines:
    """Every active plan with no lines, the oldest first."""

    rows: tuple[PlanWithoutLines, ...]

    @property
    def plans(self) -> int:
        return len(self.rows)


def plan_no_lines(database: Database) -> PlanNoLines:
    """Which active plans hold no visit lines."""
    rows: list[PlanWithoutLines] = []
    for client in client_store.list_clients(database):
        plan = plan_store.active_plan_for(database, client.id)
        if plan is None or plan.state is not PlanState.ACTIVE:
            continue
        if plan_store.plan_visits_for(database, plan.id):
            continue
        rows.append(
            PlanWithoutLines(
                plan_id=plan.id,
                client_reference=client.reference,
                client_name=client.name,
                starts_on=plan.starts_on,
                version=plan.version,
            )
        )
    rows.sort(key=lambda row: (row.starts_on, row.client_reference))
    return PlanNoLines(rows=tuple(rows))
