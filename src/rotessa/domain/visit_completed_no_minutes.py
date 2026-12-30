"""The visits marked complete that record no delivered minutes.

A visit is completed when the carer has been and gone. The delivered minutes are what the pay run
and the funder's invoice are worked out from, so a completed visit that records none is a visit
nobody can be paid for and nobody can be billed for, and the carer is short by a call they already
made.

A visit counts when it falls in the window, its state is completed, and its delivered minutes are
missing or zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import visit_reports as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CompletedWithoutMinutes:
    """One completed visit with nothing recorded as delivered."""

    visit_id: str
    carer_reference: str
    client_reference: str
    visit_date: date
    minutes_booked: int


@dataclass(frozen=True, slots=True)
class VisitCompletedNoMinutes:
    """Every such visit, by day."""

    rows: tuple[CompletedWithoutMinutes, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes_booked for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def visit_completed_no_minutes(
    database: Database, *, start: date, end: date
) -> VisitCompletedNoMinutes:
    """Which completed visits have no delivered minutes."""
    rows = [
        CompletedWithoutMinutes(
            visit_id=str(row["visit_id"]),
            carer_reference=str(row["carer"]),
            client_reference=str(row["client"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            minutes_booked=int(row["minutes"]),
        )
        for row in visit_store.completed_without_delivered_minutes(database, start=start, end=end)
    ]
    return VisitCompletedNoMinutes(rows=tuple(rows))
