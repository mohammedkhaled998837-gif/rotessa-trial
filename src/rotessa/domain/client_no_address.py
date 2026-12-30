"""The clients a carer cannot find, or cannot get in to.

An address is what a new carer is sent, and the access notes are how they get through the door.
Both are optional on the client record, so a client can be active, planned, rostered and billed
with neither: the visit happens because somebody already knows the way, and the first carer who
does not is the one who finds out.

A client counts when their care is active and either the address or the access notes are missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientWithoutAddress:
    """One active client missing where they live, how to get in, or both."""

    client_reference: str
    client_name: str
    funder_reference: str
    has_address: bool
    has_access_notes: bool


@dataclass(frozen=True, slots=True)
class ClientNoAddress:
    """Every active client missing one of the two, by reference."""

    rows: tuple[ClientWithoutAddress, ...]
    active_clients: int

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def no_address(self) -> int:
        return sum(1 for row in self.rows if not row.has_address)

    @property
    def no_access_notes(self) -> int:
        return sum(1 for row in self.rows if not row.has_access_notes)


def client_no_address(database: Database) -> ClientNoAddress:
    """Which active clients have no address or no access notes."""
    active = client_store.list_clients(database, status=ClientStatus.ACTIVE)
    rows: list[ClientWithoutAddress] = []
    for client in active:
        has_address = bool((client.address_line1 or "").strip())
        has_access_notes = bool(client.access_notes.strip())
        if has_address and has_access_notes:
            continue
        rows.append(
            ClientWithoutAddress(
                client_reference=client.reference,
                client_name=client.name,
                funder_reference=client_store.get_funder(database, client.funder_id).reference,
                has_address=has_address,
                has_access_notes=has_access_notes,
            )
        )
    rows.sort(key=lambda row: row.client_reference)
    return ClientNoAddress(rows=tuple(rows), active_clients=len(active))
