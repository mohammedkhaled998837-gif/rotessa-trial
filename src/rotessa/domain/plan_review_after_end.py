"""The plans whose review falls due after the plan has ended.

The review is the conversation that decides whether the care carries on. A review due after the
plan's last day is a review nobody will hold: the plan has already run out, so the review is never
chased, and the client's care ends without the conversation that should have renewed it.

A plan counts when it starts in the window, it has an end day, it has a review day, and the review
falls after the end.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanReviewAfterEnd:
    """One plan reviewed after it has already ended."""

    plan_id: str
    client_reference: str
    version: int
    ends_on: date
    review_due_on: date

    @property
    def days_late(self) -> int:
        return (self.review_due_on - self.ends_on).days


@dataclass(frozen=True, slots=True)
class PlanReviewAfterEndReport:
    """Every such plan."""

    rows: tuple[PlanReviewAfterEnd, ...]

    @property
    def plans(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def plan_review_after_end(
    database: Database, *, start: date, end: date
) -> PlanReviewAfterEndReport:
    """Which plans are reviewed after they end."""
    rows = [
        PlanReviewAfterEnd(
            plan_id=str(row["plan_id"]),
            client_reference=str(row["client_reference"]),
            version=int(row["version"]),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            review_due_on=date.fromisoformat(str(row["review_due_on"])),
        )
        for row in plan_store.review_due_after_the_end(database, start=start, end=end)
    ]
    return PlanReviewAfterEndReport(rows=tuple(rows))
