"""One contract, read whole, for the morning somebody decides whether to renew it.

Every fact about a contract already had its own command: the terms, the rate, the weeks that
came in under the floor, what is overdue, how much notice leaving costs. The decision needs
them together, in the order the conversation happens, and it needs them read from the same
morning so the figures cannot disagree with each other.

A review is a read. It writes nothing, and it says out loud when a contract has no terms, no
rate or no delivered week to judge, because those are the gaps that turn a renewal meeting into
a guess.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain import arrears_headroom, contract_week
from rotessa.domain import parties as party_parties
from rotessa.errors import InputError
from rotessa.store import rates as rate_store
from rotessa.store import terms as term_store
from rotessa.store.database import Database
from rotessa.store.terms import FunderTerms


@dataclass(frozen=True, slots=True)
class ReviewedWeek:
    """One week of the review window."""

    week_start: date
    minimum_minutes: int
    delivered_minutes: int

    @property
    def shortfall_minutes(self) -> int:
        return max(0, self.minimum_minutes - self.delivered_minutes)

    @property
    def met(self) -> bool:
        return self.delivered_minutes >= self.minimum_minutes


@dataclass(frozen=True, slots=True)
class ContractReview:
    """Everything the renewal decision reads, as of one morning."""

    funder_reference: str
    funder_name: str
    as_of: date
    terms: FunderTerms | None
    rate_cents: int
    weeks: tuple[ReviewedWeek, ...]
    overdue_cents: int
    arrears_limit_cents: int
    earliest_end: date | None

    @property
    def weeks_reviewed(self) -> int:
        return len(self.weeks)

    @property
    def weeks_short(self) -> int:
        return sum(1 for week in self.weeks if not week.met)

    @property
    def shortfall_minutes(self) -> int:
        return sum(week.shortfall_minutes for week in self.weeks)

    @property
    def blocked(self) -> bool:
        """Whether the arrears limit would refuse the next invoice."""
        return self.arrears_limit_cents > 0 and self.overdue_cents >= self.arrears_limit_cents


def review_contract(
    database: Database, *, funder_reference: str, as_of: date, weeks: int
) -> ContractReview:
    """Read one contract whole, over the weeks that end on the review morning.

    The window is whole weeks ending in the week of ``as_of``, counted back, so a review on a
    Thursday reads complete weeks rather than a half one that would always look short.
    """
    if weeks < 1:
        raise InputError(
            "a review reads at least one week",
            context={"field": "weeks", "value": str(weeks)},
        )
    funder = party_parties.require_funder(database, funder_reference)
    terms = term_store.terms_on(database, funder.id, as_of)
    rate_cents = rate_store.rate_on(
        database,
        rate_store.FUNDER_SCHEDULE,
        funder.id,
        as_of,
        fallback_cents=funder.hourly_rate_cents,
    )
    this_monday = as_of - timedelta(days=as_of.weekday())
    reviewed = []
    for step in range(weeks):
        week_start = this_monday - timedelta(weeks=weeks - 1 - step)
        report = contract_week.contract_week(database, week_start=week_start)
        row = next(
            (item for item in report.rows if item.funder_reference == funder.reference), None
        )
        if row is None:
            continue
        reviewed.append(
            ReviewedWeek(
                week_start=week_start,
                minimum_minutes=row.minimum_minutes,
                delivered_minutes=row.delivered_minutes,
            )
        )
    arrears = next(
        (
            row
            for row in arrears_headroom.arrears_headroom(database, as_of=as_of).rows
            if row.funder_reference == funder.reference
        ),
        None,
    )
    return ContractReview(
        funder_reference=funder.reference,
        funder_name=funder.name,
        as_of=as_of,
        terms=terms,
        rate_cents=rate_cents,
        weeks=tuple(reviewed),
        overdue_cents=0 if arrears is None else arrears.overdue_cents,
        arrears_limit_cents=0 if arrears is None else arrears.arrears_limit_cents,
        earliest_end=None if terms is None else as_of + timedelta(days=terms.notice_days),
    )
