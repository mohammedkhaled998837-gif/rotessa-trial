"""The disputes opened on an invoice that had not been issued yet.

A funder queries an invoice after it arrives. A dispute dated before the invoice was issued is a
date keyed in the wrong box: the query reads as answered before it could have been raised, and the
money it holds leaves the due figure on a day the funder never saw the bill.

A dispute counts when it was opened in the window and its day is before the invoice's issue day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DisputeBeforeIssue:
    """One dispute raised before its invoice existed."""

    dispute_id: str
    number: str
    funder_reference: str
    amount_cents: int
    opened_on: date
    issued_on: date

    @property
    def days_early(self) -> int:
        return (self.issued_on - self.opened_on).days


@dataclass(frozen=True, slots=True)
class DisputeBeforeIssueReport:
    """Every such dispute."""

    rows: tuple[DisputeBeforeIssue, ...]

    @property
    def disputes(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def dispute_before_issue(database: Database, *, start: date, end: date) -> DisputeBeforeIssueReport:
    """Which disputes were raised before their invoice was issued."""
    rows = [
        DisputeBeforeIssue(
            dispute_id=str(row["dispute_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            opened_on=date.fromisoformat(str(row["opened_on"])),
            issued_on=date.fromisoformat(str(row["issued_on"])),
        )
        for row in dispute_store.opened_before_issue(database, start=start, end=end)
    ]
    return DisputeBeforeIssueReport(rows=tuple(rows))
