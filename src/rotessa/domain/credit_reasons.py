"""What the agency took off its invoices, by the reason it wrote down, month by month.

The credit note list shows what was written off and the tax report shows what the reductions did to
the tax. Neither groups them by reason: a month where most of the money came off for one reason is a
month that points at the rota, the funder or the paperwork, and a total alone points at nothing.

Each reason is read against the month it was issued in, biggest first inside the month, and the
share is of that month's whole reduction so a reason's growth shows even when the total is flat.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote


@dataclass(frozen=True, slots=True)
class CreditReason:
    """One reason's money in one month."""

    month_start: date
    reason: str
    notes: int
    amount_cents: int
    month_total_cents: int

    @property
    def share(self) -> float:
        """This reason's part of the month's whole reduction."""
        if self.month_total_cents == 0:
            return 0.0
        return self.amount_cents / self.month_total_cents


@dataclass(frozen=True, slots=True)
class CreditReasons:
    """Every month and reason with money against it."""

    rows: tuple[CreditReason, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def reasons(self) -> int:
        return len({row.reason for row in self.rows})


def _month_start(day: date) -> date:
    return day.replace(day=1)


def credit_reasons(database: Database, *, start: date, end: date) -> CreditReasons:
    """What came off the invoices in each month, grouped by the reason written down."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    notes: Sequence[CreditNote] = credit_store.between(database, start=start, end=end)

    totals: dict[date, int] = {}
    for note in notes:
        month = _month_start(note.issued_on)
        totals[month] = totals.get(month, 0) + note.amount_cents

    grouped: dict[tuple[date, str], list[CreditNote]] = {}
    for note in notes:
        grouped.setdefault((_month_start(note.issued_on), note.reason), []).append(note)

    rows = [
        CreditReason(
            month_start=month,
            reason=reason,
            notes=len(group),
            amount_cents=sum(note.amount_cents for note in group),
            month_total_cents=totals[month],
        )
        for (month, reason), group in grouped.items()
    ]
    rows.sort(key=lambda row: (row.month_start, -row.amount_cents, row.reason))
    return CreditReasons(rows=tuple(rows))
