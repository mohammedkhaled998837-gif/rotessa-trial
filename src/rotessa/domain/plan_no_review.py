"""The active plans with no review date, so no review can ever come due.

The review lag and review value reports both read a review date. A plan written without one is never
due: the client's needs change, the plan is not looked at, and the review reports say everything is
up to date because nothing is late.

A plan counts when it is active and carries no review date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import PlanState
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanWithoutReview:
    """One active plan nobody has to review."""

    plan_id: str
    client_reference: str
    client_name: str
    starts_on: date
    version: int


@dataclass(frozen=True, slots=True)
class PlanNoReview:
    """Every active plan with no review date, the oldest first."""

    rows: tuple[PlanWithoutReview, ...]

    @property
    def plans(self) -> int:
        return len(self.rows)


def plan_no_review(database: Database) -> PlanNoReview:
    """Which active plans carry no review date."""
    rows: list[PlanWithoutReview] = []
    for client in client_store.list_clients(database):
        plan = plan_store.active_plan_for(database, client.id)
        if plan is None or plan.state is not PlanState.ACTIVE or plan.review_due_on is not None:
            continue
        rows.append(
            PlanWithoutReview(
                plan_id=plan.id,
                client_reference=client.reference,
                client_name=client.name,
                starts_on=plan.starts_on,
                version=plan.version,
            )
        )
    rows.sort(key=lambda row: (row.starts_on, row.client_reference))
    return PlanNoReview(rows=tuple(rows))
