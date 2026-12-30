"""The reminders sent before the period they bill had ended.

An invoice bills a period of care, and a reminder asks for that money once the care is done. One
sent while the period is still running chases a funder for care that has not been delivered yet,
and the funder answers with a figure that is still moving.

A reminder counts when it was sent in the window and its day is before the invoice's period end.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ReminderBeforePeriodEnd:
    """One chase sent while the care was still being delivered."""

    reminder_id: str
    number: str
    funder_reference: str
    sent_on: date
    period_end: date

    @property
    def days_early(self) -> int:
        return (self.period_end - self.sent_on).days


@dataclass(frozen=True, slots=True)
class ReminderBeforePeriodEndReport:
    """Every such reminder."""

    rows: tuple[ReminderBeforePeriodEnd, ...]

    @property
    def reminders(self) -> int:
        return len(self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def reminder_before_period_end(
    database: Database, *, start: date, end: date
) -> ReminderBeforePeriodEndReport:
    """Which reminders were sent before the period ended."""
    rows = [
        ReminderBeforePeriodEnd(
            reminder_id=str(row["reminder_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            sent_on=date.fromisoformat(str(row["sent_on"])),
            period_end=date.fromisoformat(str(row["period_end"])),
        )
        for row in reminder_store.sent_before_the_period_ended(database, start=start, end=end)
    ]
    return ReminderBeforePeriodEndReport(rows=tuple(rows))
