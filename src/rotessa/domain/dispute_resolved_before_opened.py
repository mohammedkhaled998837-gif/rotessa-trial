"""The disputes resolved before they were opened.

A query is opened when the funder raises it and resolved when they release the money. A record
whose resolution comes first says the funder answered before they asked, and the days-to-settle
report counts a negative number.

A dispute counts when it was opened in the window, both days are set, and the resolution comes
first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DisputeResolvedBeforeOpened:
    """One query settled before it was raised."""

    dispute_id: str
    number: str
    funder_reference: str
    amount_cents: int
    opened_on: date
    resolved_on: date

    @property
    def days_backwards(self) -> int:
        return (self.opened_on - self.resolved_on).days


@dataclass(frozen=True, slots=True)
class DisputeResolvedBeforeOpenedReport:
    """Every such dispute."""

    rows: tuple[DisputeResolvedBeforeOpened, ...]

    @property
    def disputes(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def dispute_resolved_before_opened(
    database: Database, *, start: date, end: date
) -> DisputeResolvedBeforeOpenedReport:
    """Which disputes were resolved before they were opened."""
    rows = [
        DisputeResolvedBeforeOpened(
            dispute_id=str(row["dispute_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            opened_on=date.fromisoformat(str(row["opened_on"])),
            resolved_on=date.fromisoformat(str(row["resolved_on"])),
        )
        for row in dispute_store.resolved_before_opened(database, start=start, end=end)
    ]
    return DisputeResolvedBeforeOpenedReport(rows=tuple(rows))
