"""The write-offs recorded before their invoice was issued.

A write-off says the agency gave up on part of an invoice the funder has. One dated before the
invoice went out gives up on a debt that was never asked for, and the loss lands in the month before
the charge that caused it.

A write-off counts when it was recorded in the window and its day is before the issue day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WriteOffBeforeIssue:
    """One loss booked before the bill existed."""

    write_off_id: str
    number: str
    funder_reference: str
    amount_cents: int
    written_off_on: date
    issued_on: date

    @property
    def days_early(self) -> int:
        return (self.issued_on - self.written_off_on).days


@dataclass(frozen=True, slots=True)
class WriteOffBeforeIssueReport:
    """Every such write-off."""

    rows: tuple[WriteOffBeforeIssue, ...]

    @property
    def write_offs(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def write_off_before_issue(
    database: Database, *, start: date, end: date
) -> WriteOffBeforeIssueReport:
    """Which write-offs came before their invoice."""
    rows = [
        WriteOffBeforeIssue(
            write_off_id=str(row["write_off_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            written_off_on=date.fromisoformat(str(row["written_off_on"])),
            issued_on=date.fromisoformat(str(row["issued_on"])),
        )
        for row in write_off_store.recorded_before_issue(database, start=start, end=end)
    ]
    return WriteOffBeforeIssueReport(rows=tuple(rows))
