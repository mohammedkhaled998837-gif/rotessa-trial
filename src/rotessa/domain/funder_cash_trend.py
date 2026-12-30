"""Which funder's money arrives, month by month.

The cash report adds up what came in a week and the per-funder figure says who paid in a
window, so a month in which one contract stopped paying while another doubled is visible
only by reading the two side by side. The month and the funder together are what a board
asks about.

A payment is counted in the month it was received and against the funder of the invoice it
settled, which is the only place the two are joined. A month with nothing from a funder is
left out rather than shown at zero: a row per funder per month would be mostly nothing, and
the months a funder is absent read as the gap they are.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderCashMonth:
    """One funder's receipts in one month."""

    month_start: date
    funder_reference: str
    amount_cents: int


@dataclass(frozen=True, slots=True)
class FunderCashTrend:
    """A window's receipts, month by month and funder by funder."""

    rows: tuple[FunderCashMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})

    def month_total(self, month_start: date) -> int:
        """What arrived in one month across every funder."""
        return sum(row.amount_cents for row in self.rows if row.month_start == month_start)


def funder_cash_trend(database: Database, *, start: date, end: date) -> FunderCashTrend:
    """The receipts in the window, month by month, each month's largest funder first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    return FunderCashTrend(
        rows=tuple(
            FunderCashMonth(month_start=month, funder_reference=funder, amount_cents=amount)
            for month, funder, amount in payment_store.received_by_funder_month(
                database, start=start, end=end
            )
        )
    )
