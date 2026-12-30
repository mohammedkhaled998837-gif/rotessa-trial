"""Which clients on the books had no visit at all in the window.

The client billing report says what each client brought in and the client silence report says who
has not been heard from. Neither names the client with a live agreement and no care delivered: a
client with a contract and no visits for a month is income that stopped unrecorded.

A client is inactive when the desk still holds them and no visit in the window names them, whatever
became of the visit, so a client whose visits were all cancelled counts as inactive.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class InactiveClient:
    """One client with nothing in the window."""

    client_reference: str


@dataclass(frozen=True, slots=True)
class ClientInactive:
    """The clients with no visit, and how many are on the books."""

    clients_on_books: int
    rows: tuple[InactiveClient, ...]

    @property
    def inactive(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the clients on the books who had nothing."""
        if self.clients_on_books == 0:
            return None
        return self.inactive / self.clients_on_books


def client_inactive(database: Database, *, start: date, end: date) -> ClientInactive:
    """Which clients had no visit in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    clients = client_store.list_clients(database)
    visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)
    seen = {visit.client_id for visit in visits}

    rows = [
        InactiveClient(client_reference=client.reference)
        for client in clients
        if client.id not in seen
    ]
    rows.sort(key=lambda row: row.client_reference)
    return ClientInactive(clients_on_books=len(clients), rows=tuple(rows))
