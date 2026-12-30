"""Which clients the complaints are about.

The complaints report says what is open and the outcomes report says how a period's complaints
ended. Neither says who they were about, and one client with four complaints is a care plan to
look at while four clients with one each is a bad month.

A complaint raised by a relative about nobody in particular names no client, so it is counted
apart rather than dropped: the number that is not about a client is part of the picture.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientComplaints:
    """One client's complaints in the window, and how many were upheld."""

    client_reference: str
    client_name: str
    complaints: int
    upheld: int


@dataclass(frozen=True, slots=True)
class ComplaintClients:
    """Every client complained about in the window, the most complaints first."""

    rows: tuple[ClientComplaints, ...]
    unnamed: int

    @property
    def complaints(self) -> int:
        return sum(row.complaints for row in self.rows) + self.unnamed

    @property
    def clients(self) -> int:
        return len(self.rows)


def complaint_clients(database: Database, *, start: date, end: date) -> ComplaintClients:
    """How many complaints each client drew in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    unnamed = 0
    for complaint in complaint_store.between(database, start=start, end=end):
        if complaint.client_id is None:
            unnamed += 1
            continue
        running = counted.setdefault(complaint.client_id, [0, 0])
        running[0] += 1
        if complaint.outcome.strip().lower() == "upheld":
            running[1] += 1
    rows: list[ClientComplaints] = []
    for client_id, (complaints, upheld) in counted.items():
        client = party_store.get_client(database, client_id)
        rows.append(
            ClientComplaints(
                client_reference=client.reference,
                client_name=client.name,
                complaints=complaints,
                upheld=upheld,
            )
        )
    return ComplaintClients(
        rows=tuple(sorted(rows, key=lambda row: (-row.complaints, row.client_reference))),
        unnamed=unnamed,
    )
