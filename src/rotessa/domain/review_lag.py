"""How late a care plan review actually happened.

The reviews report lists the plans whose review is due, which is the work waiting. It says
nothing about how long the last one took to get to, and a plan that is rewritten three weeks
after its review date every time is a review process that is not working however tidy the
due list looks.

A review is counted when the plan that replaced it started: the day the new version begins
is the day somebody decided what the client needs now, and the days between the review date
and that day are the lag. A plan with no review date recorded has no lag to give, and a plan
nobody has rewritten yet is the reviews report's question rather than this one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LateReview:
    """One review that happened, the day it was due and how late it was."""

    client_reference: str
    client_name: str
    review_due_on: date
    reviewed_on: date

    @property
    def days_late(self) -> int:
        return (self.reviewed_on - self.review_due_on).days


@dataclass(frozen=True, slots=True)
class ReviewLagReport:
    """A window's reviews that were rewritten, the latest first."""

    reviews: tuple[LateReview, ...]

    @property
    def late(self) -> int:
        return sum(1 for row in self.reviews if row.days_late > 0)

    @property
    def average_days(self) -> int:
        if not self.reviews:
            return 0
        return sum(row.days_late for row in self.reviews) // len(self.reviews)


def review_lag(database: Database, *, start: date, end: date) -> ReviewLagReport:
    """The reviews whose next plan version started in the window, latest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[LateReview] = []
    for client in client_store.list_clients(database, status=ClientStatus.ACTIVE):
        plans = sorted(plan_store.plans_for(database, client.id), key=lambda plan: plan.version)
        for earlier, later in pairwise(plans):
            if earlier.review_due_on is None or not (start <= later.starts_on <= end):
                continue
            rows.append(
                LateReview(
                    client_reference=client.reference,
                    client_name=client.name,
                    review_due_on=earlier.review_due_on,
                    reviewed_on=later.starts_on,
                )
            )
    return ReviewLagReport(
        reviews=tuple(sorted(rows, key=lambda row: (-row.days_late, row.client_reference)))
    )
