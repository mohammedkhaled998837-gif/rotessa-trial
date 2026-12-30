"""The complaints acknowledged after they were closed.

A complaint is acknowledged when the agency first answers the person who raised it. One acknowledged
after it was closed says the file was finished before anybody replied, and the response-time report
counts a reply that came after the case was already shut.

A complaint counts when it was received in the window, both days are set, and the acknowledgement
comes after the closure.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class AcknowledgedAfterClose:
    """One complaint answered after it was shut."""

    complaint_id: str
    reference: str
    client_reference: str | None
    received_on: date
    acknowledged_on: date
    closed_on: date

    @property
    def days_after(self) -> int:
        return (self.acknowledged_on - self.closed_on).days


@dataclass(frozen=True, slots=True)
class AcknowledgedAfterCloseReport:
    """Every such complaint."""

    rows: tuple[AcknowledgedAfterClose, ...]

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_acknowledged_after_close(
    database: Database, *, start: date, end: date
) -> AcknowledgedAfterCloseReport:
    """Which complaints were acknowledged after they closed."""
    rows = [
        AcknowledgedAfterClose(
            complaint_id=str(row["complaint_id"]),
            reference=str(row["reference"]),
            client_reference=None if row["client"] is None else str(row["client"]),
            received_on=date.fromisoformat(str(row["received_on"])),
            acknowledged_on=date.fromisoformat(str(row["acknowledged_on"])),
            closed_on=date.fromisoformat(str(row["closed_on"])),
        )
        for row in complaint_store.acknowledged_after_close(database, start=start, end=end)
    ]
    return AcknowledgedAfterCloseReport(rows=tuple(rows))
