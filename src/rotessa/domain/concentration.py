"""How much of the billing one funder carries, and what losing them would cost.

A margin says whether the work pays; a cash gap says when the money arrives. Neither
says whether the agency survives losing one funder, which is the question a board
asks about a contract that has quietly grown. The shares here are read from the
invoices a window issued, and they are counted in basis points so that adding three
of them up cannot drift by a rounding step. The billing is without sales tax: a tax
rate says nothing about how much of the agency's income a contract is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import net_billing
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderShare:
    """One funder's billing, and the part of the period it is."""

    funder_reference: str
    billed_cents: int
    share_bp: int


@dataclass(frozen=True, slots=True)
class Concentration:
    """A window's billing, split by the funder that was asked for it."""

    billed_cents: int
    shares: tuple[FunderShare, ...]

    @property
    def funder_count(self) -> int:
        return len(self.shares)

    @property
    def top_one_bp(self) -> int:
        """The biggest funder's share, which is the one contract that matters most."""
        return self.shares[0].share_bp if self.shares else 0

    @property
    def top_three_bp(self) -> int:
        """The three biggest funders together, with fewer than three counted once each."""
        return sum(share.share_bp for share in self.shares[:3])


@dataclass(frozen=True, slots=True)
class ConcentrationMonth:
    """One month's billing, split the same way."""

    month_start: date
    billed_cents: int
    shares: tuple[FunderShare, ...]

    @property
    def funder_count(self) -> int:
        return len(self.shares)

    @property
    def top_one_bp(self) -> int:
        return self.shares[0].share_bp if self.shares else 0

    @property
    def top_three_bp(self) -> int:
        return sum(share.share_bp for share in self.shares[:3])


def _check_window(start: date, end: date) -> None:
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )


def _shares(pairs: list[tuple[str, int]]) -> tuple[int, tuple[FunderShare, ...]]:
    """Add the billing up per funder and turn each part into a share of the whole.

    The shares are integer basis points of the same total, so a reader can add two of
    them up and compare the answer with the total without wondering where the last
    hundredth of a percent went. They can still add up to 9,999 rather than 10,000,
    which is why nothing here claims they are a complete split.
    """
    totals: dict[str, int] = {}
    for reference, amount in pairs:
        totals[reference] = totals.get(reference, 0) + amount
    billed = sum(totals.values())
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return billed, tuple(
        FunderShare(
            funder_reference=reference,
            billed_cents=amount,
            share_bp=(amount * 10_000) // billed if billed > 0 else 0,
        )
        for reference, amount in ordered
    )


def concentration(database: Database, *, start: date, end: date) -> Concentration:
    """The window's billing split by funder, biggest first.

    The window is the invoices' own issue dates: this is about what a period asked for,
    and an invoice issued in April for March's care is April's revenue as far as a
    contract's share of the year is concerned.
    """
    _check_window(start, end)
    billed, shares = _shares(
        list(net_billing.net_by_funder(database, start=start, end=end).items())
    )
    return Concentration(billed_cents=billed, shares=shares)


def concentration_by_month(
    database: Database, *, start: date, end: date
) -> list[ConcentrationMonth]:
    """The same split, month by month, with the months the window covers kept.

    A month with no billing is kept as an empty row rather than dropped: a share that
    disappears from a trend is a month somebody has to explain, and the total it leaves
    behind has to survive it.
    """
    _check_window(start, end)
    by_month: dict[str, list[tuple[str, int]]] = {}
    first = start.replace(day=1)
    while first <= end:
        by_month[first.isoformat()[:7]] = []
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    for month, reference, amount in net_billing.net_by_funder_month(database, start=start, end=end):
        by_month.setdefault(month, []).append((reference, amount))
    months: list[ConcentrationMonth] = []
    for month, pairs in sorted(by_month.items()):
        billed, shares = _shares(pairs)
        months.append(
            ConcentrationMonth(
                month_start=date.fromisoformat(f"{month}-01"),
                billed_cents=billed,
                shares=shares,
            )
        )
    return months
