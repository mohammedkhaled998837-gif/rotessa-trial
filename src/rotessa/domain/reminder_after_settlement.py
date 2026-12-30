"""The reminders sent on an invoice the funder had already settled.

A reminder asks for money that is owed. One sent after the payments add up to the invoice total
chases a funder who has already paid, which reads to them as an agency that does not know its own
ledger, and it is the complaint that follows a wrong chase.

A reminder counts when it was sent in the window, its invoice is not void, and the payments against
that invoice add up to its total or more.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ReminderAfterSettlement:
    """One reminder sent on a settled invoice."""

    reminder_id: str
    number: str
    funder_reference: str
    sent_on: date
    total_cents: int
    received_cents: int


@dataclass(frozen=True, slots=True)
class ReminderAfterSettlementReport:
    """Every such reminder."""

    rows: tuple[ReminderAfterSettlement, ...]

    @property
    def reminders(self) -> int:
        return len(self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})

    @property
    def amount_cents(self) -> int:
        return sum(row.total_cents for row in self.rows)


def reminder_after_settlement(
    database: Database, *, start: date, end: date
) -> ReminderAfterSettlementReport:
    """Which reminders chased an invoice that was already paid."""
    rows = [
        ReminderAfterSettlement(
            reminder_id=str(row["reminder_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            sent_on=date.fromisoformat(str(row["sent_on"])),
            total_cents=int(row["total"]),
            received_cents=int(row["received"]),
        )
        for row in reminder_store.sent_after_settlement(database, start=start, end=end)
    ]
    return ReminderAfterSettlementReport(rows=tuple(rows))
