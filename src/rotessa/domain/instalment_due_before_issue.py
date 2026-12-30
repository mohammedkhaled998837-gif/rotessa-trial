"""The instalments due on an invoice that had not been issued yet.

An instalment is a share of an invoice, and its due day comes after the invoice was issued. One due
before that day asks the funder for money against a bill they have not received: the collection
report counts it as due and the reminder chases it.

An instalment counts when it falls due in the window and its day is before the invoice's issue day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InstalmentDueBeforeIssue:
    """One instalment due before its invoice existed."""

    instalment_id: str
    number: str
    funder_reference: str
    sequence: int
    amount_cents: int
    due_on: date
    issued_on: date

    @property
    def days_early(self) -> int:
        return (self.issued_on - self.due_on).days


@dataclass(frozen=True, slots=True)
class InstalmentDueBeforeIssueReport:
    """Every such instalment."""

    rows: tuple[InstalmentDueBeforeIssue, ...]

    @property
    def instalments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def instalment_due_before_issue(
    database: Database, *, start: date, end: date
) -> InstalmentDueBeforeIssueReport:
    """Which instalments fall due before their invoice was issued."""
    rows = [
        InstalmentDueBeforeIssue(
            instalment_id=str(row["instalment_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            sequence=int(row["sequence"]),
            amount_cents=int(row["amount"]),
            due_on=date.fromisoformat(str(row["due_on"])),
            issued_on=date.fromisoformat(str(row["issued_on"])),
        )
        for row in instalment_store.due_before_issue(database, start=start, end=end)
    ]
    return InstalmentDueBeforeIssueReport(rows=tuple(rows))
