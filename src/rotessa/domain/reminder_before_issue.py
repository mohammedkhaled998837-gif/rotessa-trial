"""The reminders sent before the invoice they chase was issued.

A reminder asks a funder for money on an invoice they have received. One sent before the invoice
went out chases a bill nobody has: the funder answers that they have nothing to pay, and the
agency's own chase record is wrong from the first line.

A reminder counts when it was sent in the window, its invoice has an issue day, and the reminder is
dated before that day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ReminderBeforeIssue:
    """One chase sent before the bill existed."""

    reminder_id: str
    number: str
    funder_reference: str
    sent_on: date
    issued_on: date

    @property
    def days_early(self) -> int:
        return (self.issued_on - self.sent_on).days


@dataclass(frozen=True, slots=True)
class ReminderBeforeIssueReport:
    """Every such reminder."""

    rows: tuple[ReminderBeforeIssue, ...]

    @property
    def reminders(self) -> int:
        return len(self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def reminder_before_issue(
    database: Database, *, start: date, end: date
) -> ReminderBeforeIssueReport:
    """Which reminders were sent before the invoice was issued."""
    rows = [
        ReminderBeforeIssue(
            reminder_id=str(row["reminder_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            sent_on=date.fromisoformat(str(row["sent_on"])),
            issued_on=date.fromisoformat(str(row["issued_on"])),
        )
        for row in reminder_store.sent_before_issue(database, start=start, end=end)
    ]
    return ReminderBeforeIssueReport(rows=tuple(rows))
