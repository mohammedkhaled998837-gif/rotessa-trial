"""The clients whose care is active with no evacuation plan on file.

A PEEP is the page a fire officer asks for: how this person leaves the building, and who helps.
The client reports count the clients, and nothing counts the ones whose plan is missing,
because a missing document is not a row anywhere.

A client counts when their care is active and no evacuation plan is held for them.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientWithoutPeep:
    """One active client with no evacuation plan."""

    client_reference: str
    client_name: str
    funder_reference: str


@dataclass(frozen=True, slots=True)
class ClientNoPeep:
    """Every active client with no evacuation plan, and the share of the books that is."""

    rows: tuple[ClientWithoutPeep, ...]
    active_clients: int

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of active clients with nothing on file."""
        if self.active_clients == 0:
            return 0.0
        return round(100 * self.clients / self.active_clients, 1)


def client_no_peep(database: Database) -> ClientNoPeep:
    """Which active clients hold no evacuation plan."""
    active = client_store.list_clients(database, status=ClientStatus.ACTIVE)
    rows = [
        ClientWithoutPeep(
            client_reference=client.reference,
            client_name=client.name,
            funder_reference=client_store.get_funder(database, client.funder_id).reference,
        )
        for client in active
        if peep_store.for_client(database, client.id) is None
    ]
    rows.sort(key=lambda row: row.client_reference)
    return ClientNoPeep(rows=tuple(rows), active_clients=len(active))
