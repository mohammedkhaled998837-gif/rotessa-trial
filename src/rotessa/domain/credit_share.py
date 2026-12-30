"""How much of each funder's billing was corrected away.

The credits report lists the corrections and the per-funder view adds them up, so a funder
whose claims are cut reads as a number of pounds. Against the billing it came out of, the same
pounds say something else: three thousand taken off a contract worth sixty thousand is a
disagreement, and three thousand off ten thousand is a contract the agency is losing money on.

Both sides are read from the window's own dates, so the share is of the billing issued in the
window rather than of the invoices the credits happened to name. A funder with credits and no
billing in the window has no share to give and is shown with a dash.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_views
from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderCreditShare:
    """One funder's credits against the billing issued in the window."""

    funder_reference: str
    notes: int
    credited_cents: int
    billed_cents: int

    @property
    def share_bp(self) -> int | None:
        """The credits as a share of the billing, or none if nothing was billed."""
        if self.billed_cents == 0:
            return None
        return round(self.credited_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class CreditShare:
    """A window's corrections by funder, the heaviest share first."""

    funders: tuple[FunderCreditShare, ...]

    @property
    def credited_cents(self) -> int:
        return sum(row.credited_cents for row in self.funders)

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.funders)


def credit_share(database: Database, *, start: date, end: date) -> CreditShare:
    """Credits against billing, one funder at a time, the heaviest share first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    credited = {
        row.funder_reference: (row.lines, row.amount_cents)
        for row in money_views.credits_by_funder(database, start=start, end=end)
    }
    billed = dict(
        billing_store.billed_by_funder(database, start=start, end=end, before_credits=True)
    )
    rows = [
        FunderCreditShare(
            funder_reference=reference,
            notes=credited.get(reference, (0, 0))[0],
            credited_cents=credited.get(reference, (0, 0))[1],
            billed_cents=billed.get(reference, 0),
        )
        for reference in sorted(set(credited) | set(billed))
    ]
    return CreditShare(
        funders=tuple(
            sorted(
                rows,
                key=lambda row: (
                    -1 if row.share_bp is None else -row.share_bp,
                    row.funder_reference,
                ),
            )
        )
    )
