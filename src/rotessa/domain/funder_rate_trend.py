"""What each funder's hour was actually worth, month by month.

The rate gap report compares what a contract pays an hour with what an hour costs, one
contract at a time for a window. The month is what a board reads, and the effective rate is
not the contract's headline rate: a funder paying one rate for personal care and another for
night calls gets an average of the mix it bought, and a month where that average falls is a
month the mix changed or the claims were cut.

The rate is read from the invoice lines, so it is what was actually claimed rather than what
was agreed. A funder with no line in a month is left out of it rather than shown at zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderRateMonth:
    """One funder's billed minutes and money in one month."""

    month_start: date
    funder_reference: str
    minutes: int
    amount_cents: int

    @property
    def rate_cents(self) -> int:
        """What the funder's hour came to in the month."""
        if self.minutes <= 0:
            return 0
        return (self.amount_cents * 60) // self.minutes


@dataclass(frozen=True, slots=True)
class FunderRateTrend:
    """A window's effective rates, month by month and funder by funder."""

    rows: tuple[FunderRateMonth, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def rate_cents(self) -> int:
        """The window's whole billing over the minutes it claimed."""
        if self.minutes <= 0:
            return 0
        return (self.amount_cents * 60) // self.minutes


def funder_rate_trend(database: Database, *, start: date, end: date) -> FunderRateTrend:
    """Each funder's effective rate in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    return FunderRateTrend(
        rows=tuple(
            FunderRateMonth(
                month_start=month,
                funder_reference=funder,
                minutes=minutes,
                amount_cents=amount,
            )
            for month, funder, minutes, amount in billing_reports.billed_rate_by_funder_month(
                database, start=start, end=end
            )
        )
    )
