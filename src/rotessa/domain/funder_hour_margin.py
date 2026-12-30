"""What an hour of a contract's care leaves, contract by contract.

The margin report says what each contract made over a window and the hour report says what the
agency's own hour left. Neither answers the question a contract renewal asks: this contract is
big, but is its hour thin?

The figures are the margin report's own, read against the care delivered to that contract's
clients, so the two reports can never disagree about the money. Only the denominator is new.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.funder_margin import funder_margin
from rotessa.errors import InputError
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderHour:
    """One contract's billing, pay and the care they were earned on."""

    funder_reference: str
    delivered_minutes: int
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def billed_per_hour_cents(self) -> int | None:
        """What the contract paid an hour, or None when no care was delivered on it."""
        if self.delivered_minutes <= 0:
            return None
        return (self.billed_cents * 60) // self.delivered_minutes

    @property
    def paid_per_hour_cents(self) -> int | None:
        """What the care on the contract cost an hour, or None when there was none."""
        if self.delivered_minutes <= 0:
            return None
        return (self.pay_cents * 60) // self.delivered_minutes

    @property
    def margin_per_hour_cents(self) -> int | None:
        """What an hour left on this contract, or None when no care was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return (self.margin_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class FunderHourMargin:
    """Every contract, the thinnest hour first."""

    rows: tuple[FunderHour, ...]

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.rows)

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.rows)

    @property
    def margin_per_hour_cents(self) -> int | None:
        """What an hour left across the window, or None when no care was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return ((self.billed_cents - self.pay_cents) * 60) // self.delivered_minutes


def funder_hour_margin(database: Database, *, start: date, end: date) -> FunderHourMargin:
    """Each contract's billing and pay read against the care delivered on it."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    margins = funder_margin(database, start=start, end=end)
    rows = [
        FunderHour(
            funder_reference=row.funder_reference,
            delivered_minutes=row.delivered_minutes,
            billed_cents=row.billed_cents,
            pay_cents=row.pay_cents,
        )
        for row in margins.funders
    ]
    return FunderHourMargin(rows=tuple(sorted(rows, key=_thinnest_first)))


def _thinnest_first(row: FunderHour) -> tuple[bool, int, str]:
    """The thinnest hour first, and the contracts with no delivered care after them."""
    margin = row.margin_per_hour_cents
    return (margin is None, 0 if margin is None else margin, row.funder_reference)
