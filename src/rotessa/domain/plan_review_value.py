"""What the care whose plan review is overdue is worth, and how late the review is.

The reviews report lists the care plan reviews that are due. A list of dates is easy to leave
alone, because nothing on it says what it costs to leave it: the money is in the care the plan
still asks for, week after week, on an agreement nobody has looked at since.

The value is the plan as written at the contract's rate, and the lateness is counted from the day
the review fell due to the day the report is asked for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OverdueReview:
    """One client's plan whose review is late, and what its week is worth."""

    client_reference: str
    client_name: str
    version: int
    review_due_on: date
    days_late: int
    weekly_minutes: int
    weekly_value_cents: int


@dataclass(frozen=True, slots=True)
class PlanReviewValue:
    """Every plan whose review is overdue, the latest first."""

    as_of: date
    rows: tuple[OverdueReview, ...]

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents for row in self.rows)

    @property
    def weekly_minutes(self) -> int:
        return sum(row.weekly_minutes for row in self.rows)


def plan_review_value(database: Database, *, as_of: date) -> PlanReviewValue:
    """What the care behind each overdue review is worth a week."""
    rates: dict[str, int] = {}
    rows: list[OverdueReview] = []
    for plan in plan_store.plans_due_for_review(database, as_of=as_of):
        if plan.review_due_on is None:
            continue
        client = party_store.get_client(database, plan.client_id)
        rate = rates.get(client.funder_id)
        if rate is None:
            funder = party_store.get_funder(database, client.funder_id)
            rate = rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                as_of,
                fallback_cents=funder.hourly_rate_cents,
            )
            rates[client.funder_id] = rate
        minutes = plan_store.planned_minutes_per_week(database, plan.id)
        rows.append(
            OverdueReview(
                client_reference=client.reference,
                client_name=client.name,
                version=plan.version,
                review_due_on=plan.review_due_on,
                days_late=(as_of - plan.review_due_on).days,
                weekly_minutes=minutes,
                weekly_value_cents=round_half_away(minutes * rate, 60),
            )
        )
    return PlanReviewValue(
        as_of=as_of,
        rows=tuple(sorted(rows, key=lambda row: (-row.days_late, row.client_reference))),
    )
