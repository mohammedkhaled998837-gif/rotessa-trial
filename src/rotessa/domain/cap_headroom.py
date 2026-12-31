"""How much of a contract's funded week is still unbooked.

A contract funds a number of hours a week, and the plans of its clients ask for some of them.
The difference is care the agency is already paid to provide and has not been asked for: book it
and the week is billed, leave it and the allowance goes unused.

The other direction matters more. A plan that asks for more than the contract funds is care the
agency delivers and cannot bill, and it does not wait for the visit to be missed: it is in the
plans already, every week, before anybody is rostered.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database

#: Every contract and every client is read: a contract with no plan is exactly what this asks
#: about, so a truncated list would hide the answer.
FUNDER_LIMIT = 1000
CLIENT_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class ContractHeadroom:
    """One contract's funded week against what its clients' plans ask for."""

    funder_reference: str
    funder_name: str
    hourly_rate_cents: int
    funded_minutes_per_week: int | None
    planned_minutes_per_week: int
    clients: int

    @property
    def headroom_minutes(self) -> int | None:
        """Minutes a week still unbooked, or None when the contract funds no fixed week."""
        if self.funded_minutes_per_week is None:
            return None
        return self.funded_minutes_per_week - self.planned_minutes_per_week

    @property
    def over_minutes(self) -> int:
        """Minutes a week the plans ask for beyond the cap, which nobody can bill."""
        headroom = self.headroom_minutes
        return 0 if headroom is None or headroom >= 0 else -headroom

    @property
    def headroom_cents(self) -> int | None:
        """What the unbooked part of the week is worth, or None when there is no cap."""
        headroom = self.headroom_minutes
        if headroom is None:
            return None
        return round_half_away(headroom * self.hourly_rate_cents, 60)


@dataclass(frozen=True, slots=True)
class CapHeadroom:
    """Every contract's week, the ones already over their cap first."""

    as_of: date
    rows: tuple[ContractHeadroom, ...]

    @property
    def over_minutes(self) -> int:
        return sum(row.over_minutes for row in self.rows)

    @property
    def overrun_cents(self) -> int:
        """What the care planned past the caps is worth in a week."""
        total = 0
        for row in self.rows:
            headroom = row.headroom_cents
            if headroom is not None and headroom < 0:
                total -= headroom
        return total

    @property
    def headroom_cents(self) -> int:
        """What the unbooked part of every capped week is worth together."""
        total = 0
        for row in self.rows:
            headroom = row.headroom_cents
            if headroom is not None and headroom > 0:
                total += headroom
        return total


def cap_headroom(database: Database, *, as_of: date) -> CapHeadroom:
    """Each contract's funded week against the week its clients' plans ask for."""
    planned = plan_store.active_planned_minutes_by_client(database)
    clients: dict[str, int] = {}
    minutes: dict[str, int] = {}
    for client in party_store.list_clients(database):
        clients[client.funder_id] = clients.get(client.funder_id, 0) + 1
        minutes[client.funder_id] = minutes.get(client.funder_id, 0) + planned.get(client.id, 0)
    rows = [
        ContractHeadroom(
            funder_reference=funder.reference,
            funder_name=funder.name,
            hourly_rate_cents=rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                as_of,
                fallback_cents=funder.hourly_rate_cents,
            ),
            funded_minutes_per_week=funder.funded_minutes_per_week,
            planned_minutes_per_week=minutes.get(funder.id, 0),
            clients=clients.get(funder.id, 0),
        )
        for funder in party_store.list_funders(database, as_of=as_of)
    ]
    return CapHeadroom(as_of=as_of, rows=tuple(sorted(rows, key=_over_first)))


def _over_first(row: ContractHeadroom) -> tuple[bool, int, str]:
    """The contract furthest past its cap first, and the ones with no cap after them."""
    headroom = row.headroom_minutes
    return (headroom is None, 0 if headroom is None else headroom, row.funder_reference)
