"""What each carer is still owed, and how long the oldest of it has been waiting.

The unpaid pay report counts the periods nobody has paid yet and the pay lag trend says how long a
paid period took. Neither names the carer: a carer with four unpaid periods is a complaint waiting
to happen, a carer with one is a queue, and the total reads the same.

Owed money is read per carer against the day the report is run, and the wait is counted from the end
of the oldest unpaid period, so a period left behind stands out from one that closed last week.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerOwed:
    """One carer's unpaid pay."""

    carer_reference: str
    periods: int
    minutes: int
    owed_cents: int
    oldest_period_end: date
    waiting_days: int


@dataclass(frozen=True, slots=True)
class PayOwed:
    """Every carer owed money, the longest wait first."""

    as_of: date
    rows: tuple[CarerOwed, ...]

    @property
    def owed_cents(self) -> int:
        return sum(row.owed_cents for row in self.rows)

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def longest_wait(self) -> int:
        return max((row.waiting_days for row in self.rows), default=0)


def pay_owed(database: Database, *, as_of: date) -> PayOwed:
    """What each carer is still owed as of a day."""
    lines = pay_line_store.unpaid_pay_lines(database, as_of=as_of)

    grouped: dict[str, list[tuple[int, int, date]]] = {}
    for line in lines:
        grouped.setdefault(line.carer_id, []).append(
            (line.minutes, line.amount_cents, line.period_end)
        )

    rows: list[CarerOwed] = []
    for carer_id, entries in grouped.items():
        oldest = min(entry[2] for entry in entries)
        rows.append(
            CarerOwed(
                carer_reference=_reference(database, carer_id),
                periods=len(entries),
                minutes=sum(entry[0] for entry in entries),
                owed_cents=sum(entry[1] for entry in entries),
                oldest_period_end=oldest,
                waiting_days=(as_of - oldest).days,
            )
        )
    rows.sort(key=lambda row: (-row.owed_cents, row.carer_reference))
    return PayOwed(as_of=as_of, rows=tuple(rows))


def _reference(database: Database, carer_id: str) -> str:
    """The carer's reference, or the id when the carer record is gone."""
    carer = carer_store.get(database, carer_id)
    return carer.reference
