"""The complaints closed with no day they were closed on.

Closing a complaint is the moment the clock stops: the response time, the report to the funder and
the pattern of repeat complaints are all counted from the day it closed. A closed complaint with no
such day cannot be counted, so the file reads as handled while nothing dates it.

A complaint counts when it was received in the window, its state is closed, and its closing day is
missing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClosedWithoutDate:
    """One closed complaint with nothing dating the close."""

    complaint_id: str
    reference: str
    client_reference: str | None
    received_on: date


@dataclass(frozen=True, slots=True)
class ComplaintClosedNoDate:
    """Every such complaint, by the day it came in."""

    rows: tuple[ClosedWithoutDate, ...]

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_closed_no_date(
    database: Database, *, start: date, end: date
) -> ComplaintClosedNoDate:
    """Which closed complaints have no closing day."""
    rows = [
        ClosedWithoutDate(
            complaint_id=str(row["complaint_id"]),
            reference=str(row["reference"]),
            client_reference=None if row["client"] is None else str(row["client"]),
            received_on=date.fromisoformat(str(row["received_on"])),
        )
        for row in complaint_store.closed_without_a_date(database, start=start, end=end)
    ]
    return ComplaintClosedNoDate(rows=tuple(rows))
