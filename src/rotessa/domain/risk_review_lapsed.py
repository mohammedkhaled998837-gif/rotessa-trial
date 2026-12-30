"""Which client risks are past their review, and by how long.

The risk review due report says how many reviews each month brings and the risk list shows what
each client has assessed. Neither names the client whose review is months late: a high risk reviewed
four months ago is the one an inspection asks about, and a count of reviews does not say which.

An assessment counts as past its review when the review was due on or before the day the report is
run, read from the latest assessment of that kind for the client, so a review already done is not
counted.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.specs.enums import RiskKind
from rotessa.store import parties as client_store
from rotessa.store import risks as risk_store
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk


@dataclass(frozen=True, slots=True)
class LapsedReview:
    """One client and one risk whose review is past due."""

    client_reference: str
    kind: str
    level: str
    review_due_on: date
    overdue_days: int


@dataclass(frozen=True, slots=True)
class RiskReviewLapsed:
    """Every review past due, the longest overdue first."""

    as_of: date
    rows: tuple[LapsedReview, ...]

    @property
    def reviews(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})

    @property
    def high(self) -> int:
        return sum(1 for row in self.rows if row.level == "high")


def risk_review_lapsed(
    database: Database, *, as_of: date, lookback_days: int = 1095
) -> RiskReviewLapsed:
    """Which client risk reviews are past due as of a day."""
    records: Sequence[ClientRisk] = risk_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    latest: dict[tuple[str, RiskKind], ClientRisk] = {}
    for record in records:
        key = (record.client_id, record.kind)
        held = latest.get(key)
        if held is None or record.assessed_on > held.assessed_on:
            latest[key] = record

    rows: list[LapsedReview] = []
    for (client_id, kind), record in latest.items():
        if record.review_due_on > as_of:
            continue
        rows.append(
            LapsedReview(
                client_reference=_reference(database, client_id),
                kind=str(kind),
                level=str(record.level),
                review_due_on=record.review_due_on,
                overdue_days=(as_of - record.review_due_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.overdue_days, row.client_reference, row.kind))
    return RiskReviewLapsed(as_of=as_of, rows=tuple(rows))


def _reference(database: Database, client_id: str) -> str:
    """The client's reference, as the rest of the desk reads them."""
    return client_store.get_client(database, client_id).reference
