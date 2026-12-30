"""Which client risks come up for review in each month, and how serious they are.

The risk list shows what each client has assessed and the review due report shows what is late
today. Neither shows the month a batch comes up: a month with nine reviews due is a month of visits
to book, and a month where most of them are high risks makes a late review an inspection finding.

An assessment is read against the month its review falls due in, so the figure is work to plan
rather than work already done, and a high risk is counted apart from the rest.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.specs.enums import RiskLevel
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk


@dataclass(frozen=True, slots=True)
class RiskReviewMonth:
    """One month of reviews coming up."""

    month_start: date
    reviews: int
    high: int
    medium: int
    low: int
    clients: int

    @property
    def high_share(self) -> float | None:
        """The share of the month's reviews that are for a high risk."""
        if self.reviews == 0:
            return None
        return self.high / self.reviews


@dataclass(frozen=True, slots=True)
class RiskReviewDue:
    """The months of the window."""

    months: tuple[RiskReviewMonth, ...]

    @property
    def reviews(self) -> int:
        return sum(month.reviews for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def risk_review_due(database: Database, *, start: date, end: date) -> RiskReviewDue:
    """Which risk reviews fall due in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[ClientRisk] = risk_store.between(
        database, start=start - timedelta(days=366), end=end
    )

    months: list[RiskReviewMonth] = []
    for month in _span(start, end):
        due = [record for record in records if _month_start(record.review_due_on) == month]
        months.append(
            RiskReviewMonth(
                month_start=month,
                reviews=len(due),
                high=sum(1 for record in due if record.level is RiskLevel.HIGH),
                medium=sum(1 for record in due if record.level is RiskLevel.MEDIUM),
                low=sum(1 for record in due if record.level is RiskLevel.LOW),
                clients=len({record.client_id for record in due}),
            )
        )
    return RiskReviewDue(months=tuple(months))
