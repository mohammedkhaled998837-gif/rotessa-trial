"""The clients whose address cannot be placed.

A postcode is what turns a street into a district: it is how the rota decides which carer is
close enough, how the office argues a travel time, and how a new carer checks they are going to the
right place. It is optional on the client record, so an address can be complete enough to write on a
letter and still be unplaceable.

A client counts when their care is active, they have an address, and the postcode is missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientWithoutPostcode:
    """One active client whose address has no postcode."""

    client_reference: str
    client_name: str
    funder_reference: str
    address_line1: str
    city: str


@dataclass(frozen=True, slots=True)
class ClientNoPostcode:
    """Every such client, by reference."""

    rows: tuple[ClientWithoutPostcode, ...]
    addressed_clients: int

    @property
    def clients(self) -> int:
        return len(self.rows)


def client_no_postcode(database: Database) -> ClientNoPostcode:
    """Which active clients have an address with no postcode."""
    active = client_store.list_clients(database, status=ClientStatus.ACTIVE)
    rows: list[ClientWithoutPostcode] = []
    addressed = 0
    for client in active:
        street = (client.address_line1 or "").strip()
        if not street:
            continue
        addressed += 1
        if (client.postcode or "").strip():
            continue
        rows.append(
            ClientWithoutPostcode(
                client_reference=client.reference,
                client_name=client.name,
                funder_reference=client_store.get_funder(database, client.funder_id).reference,
                address_line1=street,
                city=(client.city or "").strip(),
            )
        )
    rows.sort(key=lambda row: row.client_reference)
    return ClientNoPostcode(rows=tuple(rows), addressed_clients=addressed)
