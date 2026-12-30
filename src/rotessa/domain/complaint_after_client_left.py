"""The complaints about clients whose care has ended.

A complaint is answered to somebody and closed with an outcome. When the client has left the
books, the complaint may still be the thing that ended the care, and it may also be a record keyed
against a client the family no longer recognises. The complaints reports are read by the day the
concern came in, so nothing in them says the care is over.

A complaint counts when it was received in the window and its client is not active.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import complaints as complaint_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintAfterClientLeft:
    """One complaint about a client who is no longer active."""

    reference: str
    client_reference: str
    client_status: str
    received_on: date
    state: str
    outcome: str


@dataclass(frozen=True, slots=True)
class ComplaintAfterClientLeftReport:
    """Every such complaint, the earliest first."""

    rows: tuple[ComplaintAfterClientLeft, ...]
    received: int

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_after_client_left(
    database: Database, *, start: date, end: date
) -> ComplaintAfterClientLeftReport:
    """Which complaints in the window are about a client who has left."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    received = 0
    rows: list[ComplaintAfterClientLeft] = []
    for complaint in complaint_store.between(database, start=start, end=end):
        received += 1
        if complaint.client_id is None:
            continue
        client = client_store.get_client(database, complaint.client_id)
        if client.status == ClientStatus.ACTIVE:
            continue
        rows.append(
            ComplaintAfterClientLeft(
                reference=complaint.reference,
                client_reference=client.reference,
                client_status=str(client.status),
                received_on=complaint.received_on,
                state=str(complaint.state),
                outcome=complaint.outcome,
            )
        )
    rows.sort(key=lambda row: (row.received_on, row.reference))
    return ComplaintAfterClientLeftReport(rows=tuple(rows), received=received)
