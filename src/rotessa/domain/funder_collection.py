"""How much of what each funder was billed actually arrived.

The collection rate is one figure for the agency and the days-to-pay report is one figure per
funder, so a contract that pays promptly but only three quarters of the claim reads as a good
payer and a thin contract at the same time. This puts the two sides in one row: what was
issued against a funder and what came back from them.

Both sides are read from the window's own dates, which is the honest reading of a period:
what was billed in it and what arrived in it are not the same invoices, and a contract can
look under-collected in one month and over-collected in the next. A funder with one side and
not the other keeps their row.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderCollection:
    """One funder's billing in the window and the money that came back from them."""

    funder_reference: str
    issued_cents: int
    collected_cents: int

    @property
    def share_bp(self) -> int:
        """The collected money as a share of what was issued, in basis points."""
        if self.issued_cents == 0:
            return 0
        return round(self.collected_cents * 10_000 / self.issued_cents)


@dataclass(frozen=True, slots=True)
class FunderCollectionReport:
    """A window's collection by funder, the weakest share first."""

    funders: tuple[FunderCollection, ...]

    @property
    def issued_cents(self) -> int:
        return sum(row.issued_cents for row in self.funders)

    @property
    def collected_cents(self) -> int:
        return sum(row.collected_cents for row in self.funders)

    @property
    def share_bp(self) -> int:
        if self.issued_cents == 0:
            return 0
        return round(self.collected_cents * 10_000 / self.issued_cents)


def funder_collection(database: Database, *, start: date, end: date) -> FunderCollectionReport:
    """Billing against receipts, one funder at a time, the weakest collection first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    issued = dict(billing_store.billed_by_funder(database, start=start, end=end))
    collected: dict[str, int] = {}
    for row in payment_store.received_by_funder(database, start=start, end=end):
        reference = str(row["funder"])
        collected[reference] = collected.get(reference, 0) + int(str(row["amount"]))
    rows = [
        FunderCollection(
            funder_reference=reference,
            issued_cents=issued.get(reference, 0),
            collected_cents=collected.get(reference, 0),
        )
        for reference in sorted(set(issued) | set(collected))
    ]
    return FunderCollectionReport(
        funders=tuple(sorted(rows, key=lambda row: (row.share_bp, row.funder_reference)))
    )
