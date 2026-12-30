"""The complaints nobody attached to a client.

A complaint is raised about care: a late carer, a missed visit, a hurtful word. The client it
concerns is what makes it possible to look at the visits, the carer and the plan afterwards. A
complaint with no client on it is a note in a file: it cannot be joined to anything, and the
client reports never see it.

A complaint counts when it was received in the window and carries no client.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintWithoutClient:
    """One complaint with nobody attached to it."""

    reference: str
    received_on: date
    raised_by: str
    state: str


@dataclass(frozen=True, slots=True)
class ComplaintNoClient:
    """Every complaint with no client, the oldest first."""

    rows: tuple[ComplaintWithoutClient, ...]

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_no_client(database: Database, *, start: date, end: date) -> ComplaintNoClient:
    """Which complaints received in the window carry no client."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        ComplaintWithoutClient(
            reference=complaint.reference,
            received_on=complaint.received_on,
            raised_by=complaint.raised_by,
            state=str(complaint.state),
        )
        for complaint in complaint_store.between(database, start=start, end=end)
        if complaint.client_id is None
    ]
    rows.sort(key=lambda row: (row.received_on, row.reference))
    return ComplaintNoClient(rows=tuple(rows))
