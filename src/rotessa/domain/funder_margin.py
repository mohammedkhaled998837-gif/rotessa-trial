"""What each contract actually makes.

The margin report says what the agency's month came to and the concentration report says how
much of the billing one funder carries. Neither says which contract earns its keep: a funder
can be the biggest by billing and still be the one that costs the most to serve, because the
care it buys is delivered by bank carers at a bank rate.

Billing is the invoice lines of the invoices issued in the window, attributed to the funder
that pays for the client. The cost is the pay of the care delivered in the window: each
completed visit's delivered minutes at the rate of the carer who did it. The two sides are
read from their own dates, which is why the margin is a figure for a period and not a
reconciliation of one invoice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import billing as billing_store
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderMargin:
    """One funder's billing, the pay its care took, and the margin between them."""

    funder_reference: str
    billed_cents: int
    pay_cents: int
    #: The care delivered to this contract's clients in the window, which is what the money
    #: was earned on. The margin on an hour is that money read against these minutes.
    delivered_minutes: int = 0

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def margin_bp(self) -> int:
        """The margin as a share of the billing, in basis points."""
        if self.billed_cents == 0:
            return 0
        return round(self.margin_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class FunderMarginReport:
    """A window's margin by funder, the best first."""

    funders: tuple[FunderMargin, ...]

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.funders)

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.funders)

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents


def funder_margin(database: Database, *, start: date, end: date) -> FunderMarginReport:
    """Billing against the pay of the care, one funder at a time, the best margin first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    billed = dict(billing_store.billed_by_funder(database, start=start, end=end))
    pay: dict[str, int] = {}
    minutes: dict[str, int] = {}
    rates: dict[str, int] = {}
    funder_of: dict[str, str] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0 or visit.carer_id is None:
            continue
        reference = funder_of.get(visit.client_id)
        if reference is None:
            client = party_store.get_client(database, visit.client_id)
            reference = party_store.get_funder(database, client.funder_id).reference
            funder_of[visit.client_id] = reference
        rate = rates.get(visit.carer_id)
        if rate is None:
            rate = carer_store.get(database, visit.carer_id).pay_rate_cents
            rates[visit.carer_id] = rate
        pay[reference] = pay.get(reference, 0) + round(delivered * rate / 60)
        minutes[reference] = minutes.get(reference, 0) + delivered
    rows = [
        FunderMargin(
            funder_reference=reference,
            billed_cents=billed.get(reference, 0),
            pay_cents=pay.get(reference, 0),
            delivered_minutes=minutes.get(reference, 0),
        )
        for reference in sorted(set(billed) | set(pay))
    ]
    return FunderMarginReport(
        funders=tuple(sorted(rows, key=lambda row: (-row.margin_cents, row.funder_reference)))
    )
