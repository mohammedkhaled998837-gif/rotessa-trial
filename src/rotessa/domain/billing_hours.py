"""The hours the agency delivered against the hours it billed.

Every money report starts from the invoices, so care that was delivered and never billed is
invisible to all of them: it costs the agency the carer's pay and returns nothing, and no
ageing report can show it because there is no debt to age. This puts the two side by side
month by month, so the gap is a number rather than a suspicion.

The months are read differently on each side because the two things happen at different
times: care is delivered in the month it is delivered, and it is billed on the invoice that
covers it, which may be issued later. That is why the gap is shown month by month and never
as a single figure for the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import billing_reports
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class HoursMonth:
    """One month's delivered care against the minutes billed on invoices issued in it."""

    month_start: date
    delivered_minutes: int
    billed_minutes: int

    @property
    def gap_minutes(self) -> int:
        """Minutes billed less minutes delivered: negative is care nobody billed."""
        return self.billed_minutes - self.delivered_minutes

    @property
    def gap_bp(self) -> int:
        """The gap as a share of the delivered minutes, in basis points."""
        if self.delivered_minutes == 0:
            return 0
        return round(self.gap_minutes * 10_000 / self.delivered_minutes)


@dataclass(frozen=True, slots=True)
class BillingHours:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[HoursMonth, ...]

    @property
    def delivered_minutes(self) -> int:
        return sum(month.delivered_minutes for month in self.months)

    @property
    def billed_minutes(self) -> int:
        return sum(month.billed_minutes for month in self.months)


def billing_hours(database: Database, *, start: date, end: date) -> BillingHours:
    """Delivered minutes against billed minutes, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    delivered: dict[date, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        month = visit.visit_date.replace(day=1)
        delivered[month] = delivered.get(month, 0) + (visit.minutes_delivered or 0)
    billed = billing_reports.billed_minutes_by_month(database, start=start, end=end)
    months: dict[date, list[int]] = {}
    first = start.replace(day=1)
    while first <= end:
        months[first] = [delivered.get(first, 0), billed.get(first, 0)]
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return BillingHours(
        months=tuple(
            HoursMonth(month_start=key, delivered_minutes=value[0], billed_minutes=value[1])
            for key, value in sorted(months.items())
        )
    )
