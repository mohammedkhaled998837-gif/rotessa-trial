"""Check pay against the daily rates behind the line, including separate corrections."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import payroll
from rotessa.store import carers
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RateMismatch:
    """One pay line whose money is not its minutes at its rate."""

    pay_line_id: str
    carer_reference: str
    period_end: date
    minutes: int
    amount_cents: int
    expected_cents: int

    @property
    def difference_cents(self) -> int:
        return self.amount_cents - self.expected_cents


@dataclass(frozen=True, slots=True)
class PayLineRateMismatch:
    """Every such line, by carer."""

    rows: tuple[RateMismatch, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def overpaid_cents(self) -> int:
        return sum(row.difference_cents for row in self.rows if row.difference_cents > 0)

    @property
    def short_cents(self) -> int:
        return -sum(row.difference_cents for row in self.rows if row.difference_cents < 0)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def pay_line_rate_mismatch(database: Database, *, start: date, end: date) -> PayLineRateMismatch:
    """Which pay lines do not match their minutes at the carer's rate."""
    rows: list[RateMismatch] = []
    for row in pay_line_store.amount_against_the_rate(database, start=start, end=end):
        period_end = date.fromisoformat(str(row["period_end"]))
        carer = carers.get(database, row["carer"])
        minutes = int(row["minutes"])
        expected = payroll.expected_at_rate(
            database,
            carer,
            date.fromisoformat(row["period_start"]),
            period_end,
            row["correction_id"],
            minutes,
        )
        if expected == int(row["amount"]):
            continue
        rows.append(
            RateMismatch(
                pay_line_id=str(row["pay_line_id"]),
                carer_reference=str(row["carer_reference"]),
                period_end=period_end,
                minutes=minutes,
                amount_cents=int(row["amount"]),
                expected_cents=expected,
            )
        )
    return PayLineRateMismatch(rows=tuple(rows))
