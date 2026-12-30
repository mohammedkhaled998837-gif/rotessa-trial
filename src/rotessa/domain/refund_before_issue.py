"""The refunds that went back before their invoice was issued.

A refund returns money the funder paid on an invoice they have. One dated before the invoice went
out returns money against a bill nobody has seen, and the cash report counts a return of money that
was never owed.

A refund counts when it went back in the window and its day is before the issue day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import refunds as refund_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundBeforeIssue:
    """One return of money before the bill existed."""

    refund_id: str
    number: str
    funder_reference: str
    amount_cents: int
    refunded_on: date
    issued_on: date

    @property
    def days_early(self) -> int:
        return (self.issued_on - self.refunded_on).days


@dataclass(frozen=True, slots=True)
class RefundBeforeIssueReport:
    """Every such refund."""

    rows: tuple[RefundBeforeIssue, ...]

    @property
    def refunds(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def refund_before_issue(database: Database, *, start: date, end: date) -> RefundBeforeIssueReport:
    """Which refunds came before their invoice."""
    rows = [
        RefundBeforeIssue(
            refund_id=str(row["refund_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            refunded_on=date.fromisoformat(str(row["refunded_on"])),
            issued_on=date.fromisoformat(str(row["issued_on"])),
        )
        for row in refund_store.refunded_before_issue(database, start=start, end=end)
    ]
    return RefundBeforeIssueReport(rows=tuple(rows))
