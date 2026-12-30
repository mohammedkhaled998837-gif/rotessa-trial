"""The clients with nobody to ring.

A client record carries contacts: family, a neighbour, a social worker, and one of them marked
as the person to call in an emergency. Nothing counts the clients with none, because an absent
contact is not a row: the file looks complete, and the first time somebody needs to ring, there
is no number.

A client counts when their care is active and no emergency contact is on file.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import contacts as contact_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientWithoutContact:
    """One active client with nobody marked to ring."""

    client_reference: str
    client_name: str
    funder_reference: str
    contacts: int


@dataclass(frozen=True, slots=True)
class ClientNoContact:
    """Every active client with no emergency contact, and the share of the books that is."""

    rows: tuple[ClientWithoutContact, ...]
    active_clients: int

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of active clients with nobody to ring."""
        if self.active_clients == 0:
            return 0.0
        return round(100 * self.clients / self.active_clients, 1)


def client_no_contact(database: Database) -> ClientNoContact:
    """Which active clients have no emergency contact."""
    active = client_store.list_clients(database, status=ClientStatus.ACTIVE)
    rows: list[ClientWithoutContact] = []
    for client in active:
        held = contact_store.for_client(database, client.id)
        if any(contact.is_emergency for contact in held):
            continue
        rows.append(
            ClientWithoutContact(
                client_reference=client.reference,
                client_name=client.name,
                funder_reference=client_store.get_funder(database, client.funder_id).reference,
                contacts=len(held),
            )
        )
    rows.sort(key=lambda row: row.client_reference)
    return ClientNoContact(rows=tuple(rows), active_clients=len(active))
