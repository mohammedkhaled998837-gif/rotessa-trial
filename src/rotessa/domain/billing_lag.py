"""How long each contract's period waits to be billed.

The invoice lag report says how long the agency takes to bill, month by month. A month is the
agency's own habit, and it hides the contract that is always late: one funder's invoices are built
the day the period closes and another's wait three weeks, and the agency's average is neither.

The lag is counted from the day the period ends to the day the invoice was issued, which is the
wait the funder never sees and the agency pays for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import median

from rotessa.errors import InputError
from rotessa.store import billing, billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderLag:
    """One contract's invoices in the window and how long each waited to be issued."""

    funder_reference: str
    invoices: int
    lag_days: tuple[int, ...]
    billed_cents: int

    @property
    def median_days(self) -> int | None:
        """The middle wait of the contract's invoices."""
        return round(median(self.lag_days)) if self.lag_days else None

    @property
    def worst_days(self) -> int | None:
        """The longest any of the contract's invoices waited."""
        return max(self.lag_days, default=None)


@dataclass(frozen=True, slots=True)
class BillingLag:
    """Every contract billed in the window, the slowest first."""

    rows: tuple[FunderLag, ...]

    @property
    def invoices(self) -> int:
        return sum(row.invoices for row in self.rows)

    @property
    def median_days(self) -> int | None:
        """The middle wait across every invoice in the window."""
        days = [day for row in self.rows for day in row.lag_days]
        if not days:
            return None
        return round(median(days))


def billing_lag(database: Database, *, start: date, end: date) -> BillingLag:
    """How long each contract's period waited to be billed, the slowest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    billed = dict(billing.billed_by_funder(database, start=start, end=end, by_care=True))
    waits: dict[str, list[int]] = {reference: [] for reference in billed}
    for funder, period_end, issued_on, _ in billing_reports.issued_by_funder(
        database, start=start, end=end, issues_only=True, by_care=True
    ):
        waits[funder].append((issued_on - period_end).days)
    rows = [
        FunderLag(
            funder_reference=funder,
            invoices=len(days),
            lag_days=tuple(days),
            billed_cents=billed[funder],
        )
        for funder, days in waits.items()
    ]
    return BillingLag(
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.median_days is None,
                    -(row.median_days or 0),
                    row.funder_reference,
                ),
            )
        )
    )
