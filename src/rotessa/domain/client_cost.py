"""What the care of each client costs in pay.

The unit cost report says what an hour of care costs the agency overall and the carer cost
report says it one carer at a time. Neither answers the question a contract review asks:
which of the people we look after take the most pay to serve, and whether what we are paid
for them covers it.

The cost of a client is the pay of the visits delivered to them: the minutes each carer
delivered, at that carer's own rate. Two clients with the same hours can cost very
different money, because one of them is served by a carer on a bank rate and the other by
somebody employed, and that is the difference this report exists to show.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientCost:
    """One client's delivered care and the pay it took."""

    client_reference: str
    client_name: str
    minutes: int
    cost_cents: int

    @property
    def cost_per_hour_cents(self) -> int:
        """What an hour of this client's care cost in pay."""
        if self.minutes <= 0:
            return 0
        return (self.cost_cents * 60) // self.minutes


@dataclass(frozen=True, slots=True)
class ClientCostReport:
    """A window's pay by client, the most expensive to serve first."""

    clients: tuple[ClientCost, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.clients)

    @property
    def cost_cents(self) -> int:
        return sum(row.cost_cents for row in self.clients)


def client_cost(database: Database, *, start: date, end: date) -> ClientCostReport:
    """The pay behind each client's delivered visits, most expensive first.

    Only completed visits count: a visit nobody delivered cost nothing and is not this
    report's question. A client with no delivered care is left out rather than shown at
    zero, because a client nobody has been to is the silence report's finding.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    minutes: dict[str, int] = {}
    cost: dict[str, int] = {}
    rates: dict[str, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        minutes[visit.client_id] = minutes.get(visit.client_id, 0) + delivered
        if visit.carer_id is not None:
            rate = rates.get(visit.carer_id)
            if rate is None:
                rate = carer_store.get(database, visit.carer_id).pay_rate_cents
                rates[visit.carer_id] = rate
            cost[visit.client_id] = cost.get(visit.client_id, 0) + round(delivered * rate / 60)
    rows: list[ClientCost] = []
    for client_id, delivered in minutes.items():
        client = client_store.get_client(database, client_id)
        rows.append(
            ClientCost(
                client_reference=client.reference,
                client_name=client.name,
                minutes=delivered,
                cost_cents=cost.get(client_id, 0),
            )
        )
    return ClientCostReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.cost_cents, row.client_reference)))
    )
