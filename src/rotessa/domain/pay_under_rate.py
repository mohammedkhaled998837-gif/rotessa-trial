"""Which pay lines paid a carer less than their own rate.

The pay variance report says how the pay run moved and the pay rate trend says what the agency paid
an hour. Neither finds the line paid short: a period paid at last year's rate, or a minute count
typed wrong, is money the carer did not get, and it disappears in a monthly average.

A line is short when its money is less than its own minutes at the carer's recorded pay rate. The
gap is counted against the rate, not against another line.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import payroll
from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ShortLine:
    """One pay line that paid less than the carer's rate."""

    carer_reference: str
    period_start: date
    period_end: date
    minutes: int
    paid_cents: int
    expected_cents: int

    @property
    def short_cents(self) -> int:
        return self.expected_cents - self.paid_cents


@dataclass(frozen=True, slots=True)
class PayUnderRate:
    """Every short line, the largest gap first."""

    rows: tuple[ShortLine, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def short_cents(self) -> int:
        return sum(row.short_cents for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def pay_under_rate(database: Database, *, start: date, end: date) -> PayUnderRate:
    """Which pay lines paid less than the carer's own rate."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    lines = pay_line_store.pay_lines_in(database, start=start, end=end)

    rows: list[ShortLine] = []
    for line in lines:
        carer = carer_store.get(database, line.carer_id)
        expected = payroll.expected_at_rate(
            database, carer, line.period_start, line.period_end, line.correction_id, line.minutes
        )
        if line.amount_cents >= expected:
            continue
        rows.append(
            ShortLine(
                carer_reference=carer.reference,
                period_start=line.period_start,
                period_end=line.period_end,
                minutes=line.minutes,
                paid_cents=line.amount_cents,
                expected_cents=expected,
            )
        )
    rows.sort(key=lambda row: (-row.short_cents, row.carer_reference, row.period_end))
    return PayUnderRate(rows=tuple(rows))
