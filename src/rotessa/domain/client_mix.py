"""How the client base splits across contracts, and how big the care is on each.

A concentration report reads the billing and a density report reads the map; neither says
how the care itself is distributed: how many clients a contract holds, what an average plan
on it asks for, and whether the agency is one contract with a lot of small plans or a few
contracts with heavy ones. That is the shape a new contract is priced against.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderMix:
    """One contract: the clients on it and the care their plans ask for."""

    funder_reference: str
    clients: int
    planned_minutes_per_week: int

    @property
    def minutes_per_client(self) -> int:
        """The care a client on this contract carries, on average, in whole minutes."""
        if self.clients == 0:
            return 0
        return self.planned_minutes_per_week // self.clients


def client_mix(database: Database) -> list[FunderMix]:
    """Every funder with an active client, the one carrying the most care first."""
    totals: dict[str, list[int]] = {}
    for client in party_store.list_clients(database, status=ClientStatus.ACTIVE):
        funder = party_store.get_funder(database, client.funder_id)
        entry = totals.setdefault(funder.reference, [0, 0])
        entry[0] += 1
        plan = plan_store.active_plan_for(database, client.id)
        if plan is not None:
            entry[1] += plan_store.planned_minutes_per_week(database, plan.id)
    return [
        FunderMix(
            funder_reference=reference,
            clients=counts[0],
            planned_minutes_per_week=counts[1],
        )
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]
