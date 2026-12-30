"""The clients with no number to ring them on.

A coordinator rings the client to check a change, a carer rings to say they are late, and the
office rings when a visit is missed. The number is optional on the client record, so a client can
be active, rostered and billed with nothing to ring.

A client counts when their care is active and no telephone number is on file.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientWithoutTelephone:
    """One active client with no number."""

    client_reference: str
    client_name: str
    funder_reference: str


@dataclass(frozen=True, slots=True)
class ClientNoTelephone:
    """Every active client with no number, and the share of the books that is."""

    rows: tuple[ClientWithoutTelephone, ...]
    active_clients: int

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of active clients with no number."""
        if self.active_clients == 0:
            return 0.0
        return round(100 * self.clients / self.active_clients, 1)


def client_no_telephone(database: Database) -> ClientNoTelephone:
    """Which active clients have no telephone number."""
    active = client_store.list_clients(database, status=ClientStatus.ACTIVE)
    rows = [
        ClientWithoutTelephone(
            client_reference=client.reference,
            client_name=client.name,
            funder_reference=client_store.get_funder(database, client.funder_id).reference,
        )
        for client in active
        if not (client.telephone or "").strip()
    ]
    rows.sort(key=lambda row: row.client_reference)
    return ClientNoTelephone(rows=tuple(rows), active_clients=len(active))
