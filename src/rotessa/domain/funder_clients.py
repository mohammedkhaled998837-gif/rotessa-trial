"""How many clients each contract carries, and what each of them is worth a week.

The funder hours share says how much of the rota a contract carries and the client concentration
report says how much of the billing one client is. Neither says how a contract's money is spread
inside it: a contract of four large clients and one of forty small ones are the same billing and
very different work.

The value is the plan as written at the contract's rate, so it is the week the agency has agreed to
deliver. A contract with clients but no plan lines is shown with nothing planned rather than left
out: that is a finding of its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database

#: Every contract and every client is read: an empty contract is part of the picture.
FUNDER_LIMIT = 1000
CLIENT_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class ContractClients:
    """One contract's clients and the week they ask for between them."""

    funder_reference: str
    funder_name: str
    clients: int
    weekly_minutes: int
    weekly_value_cents: int

    @property
    def average_weekly_value_cents(self) -> int:
        """What the average client on the contract is worth a week."""
        if self.clients <= 0:
            return 0
        return round(self.weekly_value_cents / self.clients)


@dataclass(frozen=True, slots=True)
class FunderClients:
    """Every contract, the most valuable week first."""

    as_of: date
    rows: tuple[ContractClients, ...]

    @property
    def clients(self) -> int:
        return sum(row.clients for row in self.rows)

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents for row in self.rows)


def funder_clients(database: Database, *, as_of: date) -> FunderClients:
    """How many clients each contract carries and what their plans are worth."""
    planned = plan_store.active_planned_minutes_by_client(database)
    counted: dict[str, int] = {}
    minutes: dict[str, int] = {}
    for client in party_store.list_clients(database):
        counted[client.funder_id] = counted.get(client.funder_id, 0) + 1
        minutes[client.funder_id] = minutes.get(client.funder_id, 0) + planned.get(client.id, 0)
    rows: list[ContractClients] = []
    for funder in party_store.list_funders(database):
        rate = rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            funder.id,
            as_of,
            fallback_cents=funder.hourly_rate_cents,
        )
        week = minutes.get(funder.id, 0)
        rows.append(
            ContractClients(
                funder_reference=funder.reference,
                funder_name=funder.name,
                clients=counted.get(funder.id, 0),
                weekly_minutes=week,
                weekly_value_cents=round_half_away(week * rate, 60),
            )
        )
    return FunderClients(
        as_of=as_of,
        rows=tuple(sorted(rows, key=lambda row: (-row.weekly_value_cents, row.funder_reference))),
    )
