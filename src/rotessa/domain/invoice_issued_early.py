"""The invoices issued before their billing period ended.

An invoice is the claim for a period that has been worked. Issuing it before the period ends
bills days that have not happened yet: the visits behind them are still moving, the minutes are a
guess, and the funder is asked for a number the agency will have to credit back.

An invoice counts when it was issued in the window, it is not void, and its issue date is before the
last day of its own period.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import coerce
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InvoiceIssuedEarly:
    """One invoice issued before its period closed."""

    invoice_reference: str
    funder_reference: str
    issued_on: date
    period_end: date
    amount_cents: int
    state: str

    @property
    def days_early(self) -> int:
        return (self.period_end - self.issued_on).days


@dataclass(frozen=True, slots=True)
class InvoiceIssuedEarlyReport:
    """Every such invoice, the earliest first."""

    rows: tuple[InvoiceIssuedEarly, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def invoice_issued_early(database: Database, *, start: date, end: date) -> InvoiceIssuedEarlyReport:
    """Which invoices in the window went out before their period closed."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        InvoiceIssuedEarly(
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            issued_on=coerce.day(str(row["issued_on"]), column="invoices.issued_on"),
            period_end=coerce.day(str(row["period_end"]), column="invoices.period_end"),
            amount_cents=int(str(row["amount"])),
            state=str(row["state"]),
        )
        for row in billing_store.issued_before_the_period_closed(database, start=start, end=end)
    ]
    return InvoiceIssuedEarlyReport(rows=tuple(rows))
