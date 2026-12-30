"""The complaints nobody told the person were being looked at.

A complaint is answered by an outcome and closed by a decision, and both reports read the answer.
Acknowledgement is the step before: the person who complained is told it was received and when to
expect an answer. A complaint that is answered without ever being acknowledged looks handled in the
file and felt ignored to the person who raised it.

A complaint counts when it was received in the window, carries no acknowledgement, and has been
waiting longer than the agency's acknowledgement timescale.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database

#: How long a complaint may wait before the person should have heard it was received.
ACKNOWLEDGEMENT_DAYS = 3


@dataclass(frozen=True, slots=True)
class UnacknowledgedComplaint:
    """One complaint nobody acknowledged."""

    reference: str
    received_on: date
    days_waiting: int
    answered: bool


@dataclass(frozen=True, slots=True)
class ComplaintNoAck:
    """Every complaint past the acknowledgement timescale, the longest wait first."""

    rows: tuple[UnacknowledgedComplaint, ...]

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_no_ack(database: Database, *, start: date, end: date) -> ComplaintNoAck:
    """Which complaints received in the window were never acknowledged."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[UnacknowledgedComplaint] = []
    for complaint in complaint_store.between(database, start=start, end=end):
        if complaint.acknowledged_on is not None:
            continue
        waited = (end - complaint.received_on).days
        if waited <= ACKNOWLEDGEMENT_DAYS:
            continue
        rows.append(
            UnacknowledgedComplaint(
                reference=complaint.reference,
                received_on=complaint.received_on,
                days_waiting=waited,
                answered=complaint.responded_on is not None,
            )
        )
    rows.sort(key=lambda row: (-row.days_waiting, row.reference))
    return ComplaintNoAck(rows=tuple(rows))
