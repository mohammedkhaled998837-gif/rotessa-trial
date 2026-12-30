"""The invoice lines whose money is not their minutes at their own rate.

A line is minutes times a rate, and the amount is the product. A line whose amount is something
else was edited by hand or keyed from a different rate, and the funder adding the page up gets a
different figure from the one the line claims.

A line counts when its invoice period starts in the window, the invoice is not void, and the amount
is not the minutes at the rate.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LineAmountMismatch:
    """One line whose money disagrees with its own arithmetic."""

    line_id: str
    number: str
    funder_reference: str
    client_reference: str
    minutes: int
    rate_cents: int
    amount_cents: int

    @property
    def expected_cents(self) -> int:
        return round(self.minutes * self.rate_cents / 60)

    @property
    def difference_cents(self) -> int:
        return self.amount_cents - self.expected_cents


@dataclass(frozen=True, slots=True)
class LineAmountMismatchReport:
    """Every such line."""

    rows: tuple[LineAmountMismatch, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def over_cents(self) -> int:
        return sum(row.difference_cents for row in self.rows if row.difference_cents > 0)

    @property
    def short_cents(self) -> int:
        return -sum(row.difference_cents for row in self.rows if row.difference_cents < 0)


def invoice_line_amount_mismatch(
    database: Database, *, start: date, end: date
) -> LineAmountMismatchReport:
    """Which invoice lines do not match their own minutes at their rate."""
    rows = [
        LineAmountMismatch(
            line_id=str(row["line_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            client_reference=str(row["client_reference"]),
            minutes=int(row["minutes"]),
            rate_cents=int(row["rate_cents"]),
            amount_cents=int(row["amount"]),
        )
        for row in billing_reports.line_amount_against_its_rate(database, start=start, end=end)
    ]
    return LineAmountMismatchReport(rows=tuple(rows))
