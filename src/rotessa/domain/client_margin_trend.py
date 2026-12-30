"""What each client made, month by month.

The client margin report subtracts the pay from the billing for a whole window, which is the
number a contract review starts from. A client whose margin is fine over six months can be
losing money every month and propped up by one good quarter, and only the month shows it.

Billing is read from the invoice lines of the invoices issued in the month and the pay from the
care delivered in it, so the two sides are read from their own dates. A client with one side
and not the other keeps the row, because a month billed with no care and a month of care with
nothing billed are both findings.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import billing_reports
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientMarginMonth:
    """One client's billing and pay in one month."""

    month_start: date
    client_reference: str
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def margin_bp(self) -> int | None:
        """The margin as a share of the billing, or none if nothing was billed."""
        if self.billed_cents == 0:
            return None
        return round(self.margin_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class ClientMarginTrend:
    """A window's margins, month by month and client by client."""

    rows: tuple[ClientMarginMonth, ...]

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.rows)

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.rows)

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents


def client_margin_trend(database: Database, *, start: date, end: date) -> ClientMarginTrend:
    """Each client's margin in each month of the window, the worst margin first in each."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    billed: dict[tuple[date, str], int] = {}
    for month, client, _minutes, amount in billing_reports.billed_lines_by_client_month(
        database, start=start, end=end
    ):
        billed[(month, client)] = billed.get((month, client), 0) + amount
    pay: dict[tuple[date, str], int] = {}
    rates: dict[str, int] = {}
    references: dict[str, str] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0 or visit.carer_id is None:
            continue
        reference = references.get(visit.client_id)
        if reference is None:
            reference = party_store.get_client(database, visit.client_id).reference
            references[visit.client_id] = reference
        rate = rates.get(visit.carer_id)
        if rate is None:
            rate = carer_store.get(database, visit.carer_id).pay_rate_cents
            rates[visit.carer_id] = rate
        key = (visit.visit_date.replace(day=1), reference)
        pay[key] = pay.get(key, 0) + round(delivered * rate / 60)
    rows = [
        ClientMarginMonth(
            month_start=month,
            client_reference=client,
            billed_cents=billed.get((month, client), 0),
            pay_cents=pay.get((month, client), 0),
        )
        for month, client in sorted(set(billed) | set(pay))
    ]
    return ClientMarginTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.month_start, row.margin_cents)))
    )
