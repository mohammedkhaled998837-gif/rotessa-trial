"""How wide the pay rates run inside each kind of contract.

A pay rate is agreed with a carer rather than with a team, so two people doing the same work can
be on very different money and nothing in the pay run says so: it adds up whatever it was given.
The spread is the figure a manager is asked about, and it is not a total.

Employed staff and bank staff are read apart, because the two are paid on different terms and
mixing them makes a spread that belongs to neither.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from rotessa.store import carers as carer_store
from rotessa.store.database import Database

#: Every carer is read: a spread is about the people at its ends.
CARER_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class PayBand:
    """One kind of contract, and the range of pay rates inside it."""

    employment: str
    carers: int
    lowest_cents: int
    median_cents: int
    highest_cents: int

    @property
    def spread_cents(self) -> int:
        """What separates the best paid carer in the band from the worst paid."""
        return self.highest_cents - self.lowest_cents

    @property
    def spread_bp(self) -> int:
        """The spread as a share of the lowest rate, in basis points."""
        if self.lowest_cents <= 0:
            return 0
        return round(self.spread_cents * 10_000 / self.lowest_cents)


@dataclass(frozen=True, slots=True)
class PaySpread:
    """Every kind of contract, the widest spread first."""

    rows: tuple[PayBand, ...]

    @property
    def carers(self) -> int:
        return sum(row.carers for row in self.rows)


def pay_spread(database: Database) -> PaySpread:
    """The range of pay rates inside each kind of contract."""
    rates: dict[str, list[int]] = {}
    for carer in carer_store.list_carers(database):
        rates.setdefault(str(carer.employment_type), []).append(carer.pay_rate_cents)
    rows = [
        PayBand(
            employment=employment,
            carers=len(cents),
            lowest_cents=min(cents),
            median_cents=round(median(cents)),
            highest_cents=max(cents),
        )
        for employment, cents in rates.items()
    ]
    return PaySpread(rows=tuple(sorted(rows, key=lambda row: (-row.spread_cents, row.employment))))
