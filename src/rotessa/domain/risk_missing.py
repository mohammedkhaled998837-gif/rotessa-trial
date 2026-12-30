"""Which clients have no risk assessment of a given kind on record at all.

The risk review due report says when reviews come up and the lapsed report names the ones past their
date. Neither finds the client never assessed: a client with no moving and handling assessment is
not overdue, because nothing was ever due.

A client counts when the desk still holds them and no assessment of the kind names them.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import RiskKind
from rotessa.store import parties as client_store
from rotessa.store import risks as risk_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MissingAssessment:
    """One client with no assessment of the kind."""

    client_reference: str


@dataclass(frozen=True, slots=True)
class RiskMissing:
    """The clients missing the assessment, and how many are on the books."""

    kind: str
    clients_on_books: int
    rows: tuple[MissingAssessment, ...]

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the clients on the books with nothing on record."""
        if self.clients_on_books == 0:
            return None
        return self.clients / self.clients_on_books


def risk_missing(database: Database, *, kind: RiskKind) -> RiskMissing:
    """Which clients have no assessment of one kind."""
    clients = client_store.list_clients(database)

    rows: list[MissingAssessment] = []
    for client in clients:
        held = risk_store.latest_per_kind(database, client.id)
        if kind in held:
            continue
        rows.append(MissingAssessment(client_reference=client.reference))
    rows.sort(key=lambda row: row.client_reference)
    return RiskMissing(kind=str(kind), clients_on_books=len(clients), rows=tuple(rows))
