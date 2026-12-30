"""The credits issued before the invoice they reduce was issued.

A credit concedes part of an invoice the funder has received. One dated before the invoice went out
reduces a bill nobody has seen: the funder is told a charge was dropped before it was made.

A credit counts when it was issued in the window and its day is before the invoice's issue day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import credits as credit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CreditBeforeIssue:
    """One credit that came before its invoice."""

    credit_id: str
    number: str
    funder_reference: str
    amount_cents: int
    issued_on: date
    invoice_issued_on: date

    @property
    def days_early(self) -> int:
        return (self.invoice_issued_on - self.issued_on).days


@dataclass(frozen=True, slots=True)
class CreditBeforeIssueReport:
    """Every such credit."""

    rows: tuple[CreditBeforeIssue, ...]

    @property
    def credits(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def credit_before_issue(database: Database, *, start: date, end: date) -> CreditBeforeIssueReport:
    """Which credits came before their invoice."""
    rows = [
        CreditBeforeIssue(
            credit_id=str(row["credit_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            issued_on=date.fromisoformat(str(row["issued_on"])),
            invoice_issued_on=date.fromisoformat(str(row["invoice_issued_on"])),
        )
        for row in credit_store.issued_before_the_invoice(database, start=start, end=end)
    ]
    return CreditBeforeIssueReport(rows=tuple(rows))
