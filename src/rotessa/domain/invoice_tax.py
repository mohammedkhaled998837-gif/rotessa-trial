"""What each month's invoices charged in tax, and at what rate.

The billing reports read the totals, and a total carries its tax inside it without saying so. Two
months that billed the same money can be two different months for the agency: the one that charged
tax collected money that belongs to somebody else, and the one that charged none kept all of it.

The rate is the tax over the subtotal, so it can be read against whatever the contract says the
charge should be. A month that billed nothing has no rate rather than a rate of zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TaxMonth:
    """One month's billing, its tax and the rate the tax came to."""

    month_start: date
    invoices: int
    subtotal_cents: int
    tax_cents: int
    total_cents: int

    @property
    def tax_bp(self) -> int | None:
        """The tax as a share of the subtotal, in basis points, or None with nothing billed."""
        if self.subtotal_cents <= 0:
            return None
        return round(self.tax_cents * 10_000 / self.subtotal_cents)


@dataclass(frozen=True, slots=True)
class InvoiceTax:
    """Every month in the window that billed, earliest first."""

    months: tuple[TaxMonth, ...]

    @property
    def tax_cents(self) -> int:
        return sum(month.tax_cents for month in self.months)

    @property
    def total_cents(self) -> int:
        return sum(month.total_cents for month in self.months)

    @property
    def tax_bp(self) -> int | None:
        """The window's tax as a share of its subtotal, or None with nothing billed."""
        subtotal = sum(month.subtotal_cents for month in self.months)
        if subtotal <= 0:
            return None
        return round(self.tax_cents * 10_000 / subtotal)


def invoice_tax(database: Database, *, start: date, end: date) -> InvoiceTax:
    """What the invoices issued in the window charged in tax, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    return InvoiceTax(
        months=tuple(
            TaxMonth(
                month_start=month,
                invoices=invoices,
                subtotal_cents=subtotal,
                tax_cents=tax,
                total_cents=total,
            )
            for month, subtotal, tax, total, invoices in billing_reports.tax_by_month(
                database, start=start, end=end
            )
        )
    )
