"""What the bank hours cost over the employed ones, month by month.

The pay mix says how much of the wage bill went to bank staff and the pay rate trend says what an
hour of paid care cost. Neither says what the bank hours cost over the employed ones, which is
the figure that decides whether a bank shift is worth booking or a contract is worth staffing.

Both sides are read from the pay mix, so the two reports can never disagree about the money; the
hours each side bought are the denominator, and a month with no hours on one side has no premium
to show rather than a premium of zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.pay_mix import pay_mix
from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PremiumMonth:
    """One month's pay to each side of the agency, and what an hour cost on each."""

    month_start: date
    employed_cents: int
    employed_minutes: int
    bank_cents: int
    bank_minutes: int

    @property
    def employed_per_hour_cents(self) -> int | None:
        """What an employed hour cost, or None when no employed hours were paid."""
        if self.employed_minutes <= 0:
            return None
        return (self.employed_cents * 60) // self.employed_minutes

    @property
    def bank_per_hour_cents(self) -> int | None:
        """What a bank hour cost, or None when no bank hours were paid."""
        if self.bank_minutes <= 0:
            return None
        return (self.bank_cents * 60) // self.bank_minutes

    @property
    def premium_cents(self) -> int | None:
        """What a bank hour cost over an employed one, or None when either side is empty."""
        bank = self.bank_per_hour_cents
        employed = self.employed_per_hour_cents
        if bank is None or employed is None:
            return None
        return bank - employed

    @property
    def premium_paid_cents(self) -> int:
        """What the month's bank hours cost over paying them at the employed hour."""
        premium = self.premium_cents
        if premium is None:
            return 0
        return round_half_away(self.bank_minutes * premium, 60)


@dataclass(frozen=True, slots=True)
class BankPremium:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[PremiumMonth, ...]

    @property
    def premium_paid_cents(self) -> int:
        return sum(month.premium_paid_cents for month in self.months)


def bank_premium(database: Database, *, start: date, end: date) -> BankPremium:
    """What a bank hour cost over an employed one, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    mix = pay_mix(database, start=start, end=end)
    return BankPremium(
        months=tuple(
            PremiumMonth(
                month_start=month.month_start,
                employed_cents=month.employed_cents,
                employed_minutes=month.employed_minutes,
                bank_cents=month.bank_cents,
                bank_minutes=month.bank_minutes,
            )
            for month in mix.months
        )
    )
