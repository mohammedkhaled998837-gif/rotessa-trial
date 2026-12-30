"""How long a period waits before it is billed.

A days-to-pay measure says how long a funder takes once they have the invoice; it says
nothing about how long the agency took to ask. The lag is the days between the end of the
period an invoice covers and the day it was issued, read per funder because the terms are
per contract and the paperwork is per contract too.

A draft has no issue date, so it has no lag yet: it is waiting, not late, and it is
counted separately rather than as a zero. A negative lag is not a mistake either: an
invoice issued before the period it covers has ended was billed in advance, and the sign
is kept so a reader can tell the two apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderLag:
    """One funder's invoices for a window, and how long they waited to be issued."""

    funder_reference: str
    invoices: int
    days_total: int
    slowest_days: int

    @property
    def average_days(self) -> int:
        """How long a period waits to be billed, rounded down to whole days."""
        if self.invoices == 0:
            return 0
        return self.days_total // self.invoices


@dataclass(frozen=True, slots=True)
class InvoiceLag:
    """A window's billing lag: the funders that billed, and the drafts still waiting."""

    funders: tuple[FunderLag, ...]
    drafts: int

    @property
    def average_days(self) -> int:
        invoices = sum(funder.invoices for funder in self.funders)
        if invoices == 0:
            return 0
        return sum(funder.days_total for funder in self.funders) // invoices

    @property
    def slowest_days(self) -> int:
        return max((funder.slowest_days for funder in self.funders), default=0)


def invoice_lag(database: Database, *, start: date, end: date) -> InvoiceLag:
    """Every invoice issued in the window, with the days its period waited for it.

    The window is the day the invoice was issued, so a period that was billed late is
    counted in the month the bill went out rather than the month the care happened.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    totals: dict[str, list[int]] = {}
    drafts = 0
    for invoice in billing_store.list_invoices(database):
        if invoice.state.value == "void":
            continue
        if invoice.issued_on is None:
            if start <= invoice.period_end <= end:
                drafts += 1
            continue
        if invoice.issued_on < start or invoice.issued_on > end:
            continue
        funder = party_store.get_funder(database, invoice.funder_id)
        days = (invoice.issued_on - invoice.period_end).days
        entry = totals.setdefault(funder.reference, [0, 0, 0])
        entry[0] += 1
        entry[1] += days
        entry[2] = max(entry[2], days)
    return InvoiceLag(
        funders=tuple(
            FunderLag(
                funder_reference=reference,
                invoices=counts[0],
                days_total=counts[1],
                slowest_days=counts[2],
            )
            for reference, counts in sorted(
                totals.items(), key=lambda item: (-(item[1][1] // max(item[1][0], 1)), item[0])
            )
        ),
        drafts=drafts,
    )
