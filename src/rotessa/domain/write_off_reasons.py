"""What the agency gave up on collecting, by the reason it wrote down, month by month.

The write-off list shows what was given up and the aged debt report shows what is still owed.
Neither groups the write-offs by reason: a month where most of the money went for one reason is a
month that points at the funder, the paperwork or the rota, and a total alone points at nothing.

Each reason is read against the month it was written off in, biggest first inside the month, and the
share is of that month's whole write-off so a reason's growth shows even when the total is flat.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database
from rotessa.store.records import WriteOff


@dataclass(frozen=True, slots=True)
class WriteOffReason:
    """One reason's money in one month."""

    month_start: date
    reason: str
    write_offs: int
    amount_cents: int
    month_total_cents: int

    @property
    def share(self) -> float:
        """This reason's part of the month's whole write-off."""
        if self.month_total_cents == 0:
            return 0.0
        return self.amount_cents / self.month_total_cents


@dataclass(frozen=True, slots=True)
class WriteOffReasons:
    """Every month and reason with money against it."""

    rows: tuple[WriteOffReason, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def reasons(self) -> int:
        return len({row.reason for row in self.rows})


def _month_start(day: date) -> date:
    return day.replace(day=1)


def write_off_reasons(database: Database, *, start: date, end: date) -> WriteOffReasons:
    """What was given up in each month, grouped by the reason written down."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[WriteOff] = write_off_store.between(database, start=start, end=end)

    totals: dict[date, int] = {}
    for record in records:
        month = _month_start(record.written_off_on)
        totals[month] = totals.get(month, 0) + record.amount_cents

    grouped: dict[tuple[date, str], list[WriteOff]] = {}
    for record in records:
        grouped.setdefault((_month_start(record.written_off_on), record.reason), []).append(record)

    rows = [
        WriteOffReason(
            month_start=month,
            reason=reason,
            write_offs=len(group),
            amount_cents=sum(record.amount_cents for record in group),
            month_total_cents=totals[month],
        )
        for (month, reason), group in grouped.items()
    ]
    rows.sort(key=lambda row: (row.month_start, -row.amount_cents, row.reason))
    return WriteOffReasons(rows=tuple(rows))
