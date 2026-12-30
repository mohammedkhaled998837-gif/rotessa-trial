"""The plans whose first review falls due before the plan starts.

A review is a look at care that has been running. One due before the plan starts asks the office
to review care nobody has received yet: the review pack lists it, the client is rung about a plan
that has not begun, and the date the review should have been on is not recorded anywhere.

A plan counts when it carries a review date and that date is before the day the plan starts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanReviewedEarly:
    """One plan reviewed before it began."""

    plan_id: str
    client_reference: str
    version: int
    starts_on: date
    review_due_on: date

    @property
    def days_early(self) -> int:
        return (self.starts_on - self.review_due_on).days


@dataclass(frozen=True, slots=True)
class PlanReviewBeforeStart:
    """Every such plan, by client."""

    rows: tuple[PlanReviewedEarly, ...]

    @property
    def plans(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def plan_review_before_start(database: Database) -> PlanReviewBeforeStart:
    """Which plans come due for review before they start."""
    rows = [
        PlanReviewedEarly(
            plan_id=str(row["plan_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            version=int(str(row["version"])),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            review_due_on=date.fromisoformat(str(row["review_due_on"])),
        )
        for row in plan_store.review_before_it_starts(database)
    ]
    return PlanReviewBeforeStart(rows=tuple(rows))
