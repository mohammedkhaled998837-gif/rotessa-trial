"""
What each contract made, month by month. The funder margin report gives one window per
contract and the margin report gives the agency's own month. Neither shows a contract that
was profitable last quarter and is not this one: the window averages the two together and
the agency's month buries it in the other contracts. The first bill belongs beside the care.
Later corrections appear in the month they were posted.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderMonthMargin:
    """One contract's billing, pay and margin in one month."""

    funder_reference: str
    month_start: date
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents


@dataclass(frozen=True, slots=True)
class FunderMarginTrend:
    """Every contract and month with money in it, a contract's months read together."""

    rows: tuple[FunderMonthMargin, ...]

    @property
    def margin_cents(self) -> int:
        return sum(row.margin_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def funder_margin_trend(database: Database, *, start: date, end: date) -> FunderMarginTrend:
    """What each contract made in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    billed: dict[tuple[str, date], int] = {}
    for month, funder, amount in billing_store.billed_by_funder_month(
        database, start=start, end=end, by_care=True
    ):
        key = (funder, date(int(month[:4]), int(month[5:7]), 1))
        billed[key] = billed.get(key, 0) + amount
    pay: dict[tuple[str, date], int] = {}
    rates: dict[str, int] = {}
    references: dict[str, str] = {}
    for movement in visit_store.care_movements(database, start=start, end=end):
        visit = movement.visit
        delivered = movement.minutes
        if delivered == 0 or visit.carer_id is None:
            continue
        reference = references.get(visit.client_id)
        if reference is None:
            client = party_store.get_client(database, visit.client_id)
            reference = party_store.get_funder(database, client.funder_id).reference
            references[visit.client_id] = reference
        rate = rates.get(visit.carer_id)
        if rate is None:
            rate = carer_store.get(database, visit.carer_id).pay_rate_cents
            rates[visit.carer_id] = rate
        key = (reference, movement.day_on.replace(day=1))
        pay[key] = pay.get(key, 0) + movement.value_at(rate)
    rows = [
        FunderMonthMargin(
            funder_reference=funder,
            month_start=month,
            billed_cents=billed.get((funder, month), 0),
            pay_cents=pay.get((funder, month), 0),
        )
        for funder, month in set(billed) | set(pay)
    ]
    return FunderMarginTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.funder_reference, row.month_start)))
    )
