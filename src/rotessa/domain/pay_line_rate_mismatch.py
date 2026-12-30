"""The pay lines whose money is not their minutes at the carer's rate.

A pay line is minutes times a rate. The rate is the carer's own, unless a scheduled change came in
before the period closed, in which case the schedule prices it. A line that carries different money
from that arithmetic was edited by hand, priced with the wrong rate, or paid for a run that was
worked at a different grade, and the carer is short or the agency has overpaid.

A line counts when it falls in the window, it is not voided, the carer has a rate for the day the
period closed, and the money on the line is not the money the arithmetic gives.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import pay_lines as pay_line_store
from rotessa.store import rates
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
        rate = rates.rate_on(
            database,
            rates.CARER_SCHEDULE,
            str(row["carer"]),
            period_end,
            fallback_cents=int(row["base_rate"]),
        )
        minutes = int(row["minutes"])
        expected = round(minutes * rate / 60)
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
