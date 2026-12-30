"""What each client makes, once the pay is taken off.

The client billing report says what a client was billed and the client cost report says what
their care cost in pay; the two are read together in every contract review and never
subtracted anywhere. This is the subtraction: the clients who pay for the office and the
ones the agency is quietly subsidising.

Billing comes from the invoice lines of the invoices issued in the window and the pay from
the care delivered in it, so the two sides are read from their own dates. A client with one
side and not the other keeps their row: a client billed with no delivered care and a client
cared for with nothing billed are both findings, and hiding either would hide the leak.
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
class ClientMargin:
    """One client's billing, the pay their care took, and the margin between them."""

    client_reference: str
    client_name: str
    billed_cents: int
    pay_cents: int
    #: The care delivered to this client in the window, which is what the two sides were earned
    #: on. The margin on an hour is the same money read against these minutes.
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
class ClientMarginReport:
    """A window's margin by client, the best first."""

    clients: tuple[ClientMargin, ...]

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.clients)

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.clients)

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents


def client_margin(database: Database, *, start: date, end: date) -> ClientMarginReport:
    """Billing against the pay of the care, one client at a time, the best margin first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    billed = {
        str(row["client"]): int(str(row["amount"]))
        for row in billing_reports.billed_lines_by_client(database, start=start, end=end)
    }
    pay: dict[str, int] = {}
    minutes: dict[str, int] = {}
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
        pay[reference] = pay.get(reference, 0) + round(delivered * rate / 60)
        minutes[reference] = minutes.get(reference, 0) + delivered
    names: dict[str, str] = {}
    rows: list[ClientMargin] = []
    for reference in sorted(set(billed) | set(pay)):
        client = party_store.find_client(database, reference)
        name = "" if client is None else client.name
        names[reference] = name
        rows.append(
            ClientMargin(
                client_reference=reference,
                client_name=name,
                billed_cents=billed.get(reference, 0),
                pay_cents=pay.get(reference, 0),
                delivered_minutes=minutes.get(reference, 0),
            )
        )
    return ClientMarginReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.margin_cents, row.client_reference)))
    )
