"""The invoices whose lines claim more minutes than the invoice says it billed.

The minutes on the lines are the care the page bills for, and the invoice carries one figure for
them. Lines that claim more bill for care that was never delivered, and the funder's own count
disagrees with the total at the bottom of the page.

An invoice counts when its period starts in the window, it is not void, and its lines claim more
minutes than the invoice carries.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LineMinutesOverTotal:
    """One invoice whose lines claim too many minutes."""

    invoice_id: str
    number: str
    funder_reference: str
    minutes_billed: int
    on_the_lines: int

    @property
    def excess_minutes(self) -> int:
        return self.on_the_lines - self.minutes_billed


@dataclass(frozen=True, slots=True)
class LineMinutesOverTotalReport:
    """Every such invoice."""

    rows: tuple[LineMinutesOverTotal, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def excess_minutes(self) -> int:
        return sum(row.excess_minutes for row in self.rows)


def invoice_line_minutes_over_total(
    database: Database, *, start: date, end: date
) -> LineMinutesOverTotalReport:
    """Which invoices bill more minutes on their lines than they carry."""
    rows = [
        LineMinutesOverTotal(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            minutes_billed=int(row["minutes_billed"]),
            on_the_lines=int(row["on_the_lines"]),
        )
        for row in billing_reports.lines_over_the_invoice_minutes(database, start=start, end=end)
    ]
    return LineMinutesOverTotalReport(rows=tuple(rows))
