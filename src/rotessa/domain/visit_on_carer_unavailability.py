"""The visits booked on a day their carer is marked unavailable.

Unavailability is the carer telling the agency about days they cannot work that are not part of
their weekly pattern: a hospital appointment, a funeral, a week away. A visit assigned inside one of
those blocks is a booking the carer has already said they cannot do.

A visit counts when it falls in the window, it is not cancelled, it has a carer, and its day falls
inside a block that carer is unavailable for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import visit_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitOnUnavailability:
    """One visit booked inside a carer's own unavailable block."""

    visit_id: str
    carer_reference: str
    client_reference: str
    visit_date: date
    starts_on: date
    ends_on: date
    reason: str


@dataclass(frozen=True, slots=True)
class VisitOnUnavailabilityReport:
    """Every such visit, by day."""

    rows: tuple[VisitOnUnavailability, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_on_carer_unavailability(
    database: Database, *, start: date, end: date
) -> VisitOnUnavailabilityReport:
    """Which visits are booked on a day their carer cannot work."""
    rows = [
        VisitOnUnavailability(
            visit_id=str(row["visit_id"]),
            carer_reference=str(row["carer_reference"]),
            client_reference=str(row["client"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            reason=str(row["reason"]),
        )
        for row in visit_reports.on_carer_unavailability(database, start=start, end=end)
    ]
    return VisitOnUnavailabilityReport(rows=tuple(rows))
