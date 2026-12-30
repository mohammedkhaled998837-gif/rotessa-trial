"""The contracts that agree no time to pay.

Payment terms are the number of days a funder has before an invoice is late. Every report that
chases money, ages debt or argues an arrears limit counts from the due date, and the due date is the
issue date plus these days. Terms of zero are allowed on the record and mean the invoice is due the
day it is issued, which is not a term anybody agreed: it is the field left as it came.

A funder counts when it is active and its terms are zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import SystemClock
from rotessa.specs.enums import FunderStatus
from rotessa.store import parties as funder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderWithoutTerms:
    """One contract with no payment window agreed."""

    funder_reference: str
    funder_name: str
    hourly_rate_cents: int
    funded_minutes_per_week: int | None


@dataclass(frozen=True, slots=True)
class FunderNoTerms:
    """Every such contract, by reference."""

    rows: tuple[FunderWithoutTerms, ...]
    active_funders: int

    @property
    def funders(self) -> int:
        return len(self.rows)


def funder_no_terms(database: Database, *, as_of: date | None = None) -> FunderNoTerms:
    """Which active contracts agree no days to pay."""
    funders = funder_store.list_funders(database, as_of=as_of or SystemClock().today())
    active = [funder for funder in funders if funder.status == FunderStatus.ACTIVE]
    rows = [
        FunderWithoutTerms(
            funder_reference=funder.reference,
            funder_name=funder.name,
            hourly_rate_cents=funder.hourly_rate_cents,
            funded_minutes_per_week=funder.funded_minutes_per_week,
        )
        for funder in active
        if funder.payment_terms_days == 0
    ]
    rows.sort(key=lambda row: row.funder_reference)
    return FunderNoTerms(rows=tuple(rows), active_funders=len(active))
