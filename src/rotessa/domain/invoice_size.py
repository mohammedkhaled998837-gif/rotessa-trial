"""The size of the invoices an agency issues.

The ageing report says what is unpaid and the lag report says how long a period waits to be
billed. Neither says how the invoices themselves are shaped: an agency issuing two large
invoices a month and one issuing forty small ones have the same billing and very different
office work, and a month where the invoices halve in size is a month somebody changed how
the periods are cut.

The invoices are read by the month they were issued in, which is when the funder saw them,
and a void invoice is left out because it was never seen.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InvoiceMonth:
    """One month's invoices, what they came to and the largest of them."""

    month_start: date
    invoices: int
    billed_cents: int
    largest_cents: int

    @property
    def average_cents(self) -> int:
        """What an invoice came to in the month, on average."""
        if self.invoices == 0:
            return 0
        return self.billed_cents // self.invoices


@dataclass(frozen=True, slots=True)
class InvoiceSizeReport:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[InvoiceMonth, ...]

    @property
    def invoices(self) -> int:
        return sum(month.invoices for month in self.months)

    @property
    def billed_cents(self) -> int:
        return sum(month.billed_cents for month in self.months)


def invoice_size(database: Database, *, start: date, end: date) -> InvoiceSizeReport:
    """The invoices issued in the window, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted = {
        month: (invoices, total, largest)
        for month, invoices, total, largest in billing_reports.issued_invoices_by_month(
            database, start=start, end=end
        )
    }
    months: list[InvoiceMonth] = []
    first = start.replace(day=1)
    while first <= end:
        invoices, total, largest = counted.get(first, (0, 0, 0))
        months.append(
            InvoiceMonth(
                month_start=first,
                invoices=invoices,
                billed_cents=total,
                largest_cents=largest,
            )
        )
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return InvoiceSizeReport(months=tuple(months))
