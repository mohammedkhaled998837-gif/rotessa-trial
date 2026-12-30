"""The complaints that were closed without saying how.

A complaint is closed when the office has answered it: what was wrong, what was done, and what the
person was told. The outcome field is that answer. A complaint closed with nothing in it leaves the
record saying a family raised a concern and somebody decided it was over, which is the first
thing an inspection asks for and the last thing anybody can reconstruct from memory months later.

A complaint counts when it was received in the window, its state is closed, and the outcome is
blank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintWithoutOutcome:
    """One closed complaint with nothing recorded as its outcome."""

    reference: str
    client_reference: str
    received_on: date
    closed_on: date


@dataclass(frozen=True, slots=True)
class ComplaintNoOutcome:
    """Every such complaint, the earliest received first."""

    rows: tuple[ComplaintWithoutOutcome, ...]
    closed: int

    @property
    def complaints(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of the window's closed complaints with no outcome."""
        if self.closed == 0:
            return 0.0
        return round(100 * self.complaints / self.closed, 1)


def complaint_no_outcome(database: Database, *, start: date, end: date) -> ComplaintNoOutcome:
    """Which complaints received in the window were closed with no outcome."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    closed = 0
    rows: list[ComplaintWithoutOutcome] = []
    for complaint in complaint_store.between(database, start=start, end=end):
        if complaint.state != ComplaintState.CLOSED:
            continue
        closed += 1
        if (complaint.outcome or "").strip():
            continue
        if complaint.client_id is None:
            client_reference = ""
        else:
            client_reference = client_store.get_client(database, complaint.client_id).reference
        rows.append(
            ComplaintWithoutOutcome(
                reference=complaint.reference,
                client_reference=client_reference,
                received_on=complaint.received_on,
                closed_on=complaint.closed_on or complaint.received_on,
            )
        )
    rows.sort(key=lambda row: (row.received_on, row.reference))
    return ComplaintNoOutcome(rows=tuple(rows), closed=closed)
