"""The invoices whose own page does not add up to the total they claim.

An invoice prints its lines, its tax and what was retained, and then a total. The reader adds the
first three up and expects the fourth. When ``lines + tax - retained`` is not the total, the page
is wrong on its face: the funder pays the total and the ledger carries a different figure, so the
invoice and the books disagree by the difference for as long as nobody looks.

The line sum is taken from the lines themselves, so an invoice whose subtotal drifted from its own
lines is caught by the same row. A void invoice claims nothing and is left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TotalMismatch:
    """One invoice whose page does not add up to its total."""

    number: str
    subtotal_cents: int
    lines_total_cents: int
    tax_cents: int
    retained_cents: int
    total_cents: int

    @property
    def difference_cents(self) -> int:
        """What the page adds up to, less the total it claims."""
        return self.lines_total_cents + self.tax_cents - self.retained_cents - self.total_cents


@dataclass(frozen=True, slots=True)
class TotalMismatchReport:
    """Every such invoice."""

    rows: tuple[TotalMismatch, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def over_cents(self) -> int:
        return sum(row.difference_cents for row in self.rows if row.difference_cents > 0)

    @property
    def short_cents(self) -> int:
        return -sum(row.difference_cents for row in self.rows if row.difference_cents < 0)


def invoice_total_mismatch(database: Database, *, start: date, end: date) -> TotalMismatchReport:
    """Which invoices do not add up to their own total."""
    rows = []
    for row in billing_reports.invoice_totals_against_their_lines(database, start=start, end=end):
        candidate = TotalMismatch(
            number=str(row["number"]),
            subtotal_cents=int(row["subtotal"]),
            lines_total_cents=int(row["lines_total"]),
            tax_cents=int(row["tax"]),
            retained_cents=int(row["retained"]),
            total_cents=int(row["total"]),
        )
        if candidate.difference_cents != 0:
            rows.append(candidate)
    return TotalMismatchReport(rows=tuple(rows))
