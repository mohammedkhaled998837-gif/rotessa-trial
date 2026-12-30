"""The complaints that do not say who raised them.

A complaint is answered to somebody: a client, a daughter, a social worker. The raised-by field is
who that is, and it decides who gets the reply and whose name goes in the file. The field is free
text, so a complaint can be logged with the concern and nobody attached to it, and the office then
answers into the air.

A complaint counts when it was received in the window and the raised-by field is blank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintWithoutRaisedBy:
    """One complaint with nobody attached to it."""

    reference: str
    client_reference: str
    received_on: date
    state: str
    summary: str


@dataclass(frozen=True, slots=True)
class ComplaintNoRaisedBy:
    """Every such complaint, the earliest received first."""

    rows: tuple[ComplaintWithoutRaisedBy, ...]
    received: int

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_no_raised_by(database: Database, *, start: date, end: date) -> ComplaintNoRaisedBy:
    """Which complaints received in the window do not say who raised them."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    received = 0
    rows: list[ComplaintWithoutRaisedBy] = []
    for complaint in complaint_store.between(database, start=start, end=end):
        received += 1
        if (complaint.raised_by or "").strip():
            continue
        if complaint.client_id is None:
            client_reference = ""
        else:
            client_reference = client_store.get_client(database, complaint.client_id).reference
        rows.append(
            ComplaintWithoutRaisedBy(
                reference=complaint.reference,
                client_reference=client_reference,
                received_on=complaint.received_on,
                state=str(complaint.state),
                summary=complaint.summary,
            )
        )
    rows.sort(key=lambda row: (row.received_on, row.reference))
    return ComplaintNoRaisedBy(rows=tuple(rows), received=received)
