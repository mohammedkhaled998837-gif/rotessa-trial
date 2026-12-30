"""How much of the billing the agency gave up on, month by month.

The write-offs report lists what was written off in a period and the bad debt report says what
could still fail to arrive. Neither says how much of a month's billing was abandoned, which is
the figure a board asks for: two thousand pounds written off in a month that billed forty
thousand is a different month from the same two thousand in a month that billed four hundred.

The write-offs are read in the month they were issued and the billing in the month its
invoices were issued, because those are the two dates the records carry. A month with no
billing keeps its row and shows a dash rather than a share.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_views
from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WriteOffMonth:
    """One month's write-offs against the billing they came out of."""

    month_start: date
    write_offs: int
    written_off_cents: int
    billed_cents: int

    @property
    def share_bp(self) -> int | None:
        """The write-offs as a share of the month's billing, or none if nothing was billed."""
        if self.billed_cents == 0:
            return None
        return round(self.written_off_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class WriteOffShare:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[WriteOffMonth, ...]

    @property
    def written_off_cents(self) -> int:
        return sum(month.written_off_cents for month in self.months)

    @property
    def billed_cents(self) -> int:
        return sum(month.billed_cents for month in self.months)


def write_off_share(database: Database, *, start: date, end: date) -> WriteOffShare:
    """The money given up on, month by month, against that month's billing."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    written = {
        row.month_start: (row.lines, row.amount_cents)
        for row in money_views.write_offs_by_month(database, start=start, end=end)
    }
    billed: dict[date, int] = {}
    for month, _funder, amount in billing_store.billed_by_funder_month(
        database, start=start, end=end
    ):
        year, number = month.split("-")
        key = date(int(year), int(number), 1)
        billed[key] = billed.get(key, 0) + amount
    months: list[WriteOffMonth] = []
    first = start.replace(day=1)
    while first <= end:
        count, amount = written.get(first, (0, 0))
        months.append(
            WriteOffMonth(
                month_start=first,
                write_offs=count,
                written_off_cents=amount,
                billed_cents=billed.get(first, 0),
            )
        )
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return WriteOffShare(months=tuple(months))
