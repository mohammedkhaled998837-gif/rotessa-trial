"""Which clients have no risk assessment on record at all.

The risk review due report counts what comes up and the missing report asks after one kind. A client
with no assessment of any kind is the case those reports cannot see: every kind is missing, so
nothing is overdue, and the file reads as complete.

A client counts when the desk still holds them and the risk record holds nothing for them.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.store import parties as client_store
from rotessa.store import risks as risk_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnassessedClient:
    """One client with nothing on the risk record."""

    client_reference: str


@dataclass(frozen=True, slots=True)
class RiskNone:
    """The clients with no assessment, and how many are on the books."""

    clients_on_books: int
    rows: tuple[UnassessedClient, ...]

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the clients on the books with nothing on record."""
        if self.clients_on_books == 0:
            return None
        return self.clients / self.clients_on_books


def risk_none(database: Database) -> RiskNone:
    """Which clients have no risk assessment of any kind."""
    clients = client_store.list_clients(database)

    rows: list[UnassessedClient] = []
    for client in clients:
        if risk_store.for_client(database, client.id):
            continue
        rows.append(UnassessedClient(client_reference=client.reference))
    rows.sort(key=lambda row: row.client_reference)
    return RiskNone(clients_on_books=len(clients), rows=tuple(rows))
