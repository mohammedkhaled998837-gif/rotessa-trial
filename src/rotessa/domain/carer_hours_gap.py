"""
The hours the team was contracted for against the hours it delivered, month by month. The
utilisation report gives one window for the whole team. A window hides the month where the
team was paid for a week it did not work: the contracted hours are a promise to the carer,
and the delivered hours are what the agency billed for. The contracted side is each carer's
week scaled to the days of the month and counted from the day the carer was taken on,
because a carer who joined in March was not contracted for January. It is a promise measured
in weeks rather than a rota, so the figure is an expectation and not a shift list.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo

from rotessa.clock import UTC, day_of
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: Every carer is read: the contracted side is the team, not the ones who delivered.
CARER_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class GapMonth:
    """One month's contracted hours against the hours delivered."""

    month_start: date
    contracted_minutes: int
    delivered_minutes: int

    @property
    def gap_minutes(self) -> int:
        """Delivered minutes less contracted ones: negative is a week the team did not work."""
        return self.delivered_minutes - self.contracted_minutes

    @property
    def gap_bp(self) -> int:
        """The gap as a share of the contracted hours, in basis points."""
        if self.contracted_minutes <= 0:
            return 0
        return round(self.gap_minutes * 10_000 / self.contracted_minutes)


@dataclass(frozen=True, slots=True)
class CarerHoursGap:
    """Every month in the window, earliest first, with the quiet months kept."""

    rows: tuple[GapMonth, ...]

    @property
    def gap_minutes(self) -> int:
        return sum(row.gap_minutes for row in self.rows)


def carer_hours_gap(
    database: Database, *, start: date, end: date, zone: tzinfo = UTC
) -> CarerHoursGap:
    """The contracted hours against the delivered ones, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    carers = [
        (day_of(carer.created_at, zone=zone), carer.contracted_minutes_per_week)
        for carer in carer_store.list_carers(database)
    ]
    delivered: dict[date, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered_minutes = visit.minutes_delivered or 0
        if delivered_minutes <= 0:
            continue
        month = visit.visit_date.replace(day=1)
        delivered[month] = delivered.get(month, 0) + delivered_minutes
    rows: list[GapMonth] = []
    month = start.replace(day=1)
    while month <= end:
        month_end = _month_end(month)
        contracted = 0
        for joined, weekly in carers:
            if joined > month_end:
                continue
            worked = (month_end - max(joined, month)).days + 1
            contracted += round(weekly * worked / 7)
        rows.append(
            GapMonth(
                month_start=month,
                contracted_minutes=contracted,
                delivered_minutes=delivered.get(month, 0),
            )
        )
        month = _next_month(month)
    return CarerHoursGap(rows=tuple(rows))


def _month_end(month: date) -> date:
    """The last day of the month a month start belongs to."""
    following = _next_month(month)
    return following.fromordinal(following.toordinal() - 1)


def _next_month(month: date) -> date:
    """The first day of the month after the one given."""
    if month.month == 12:
        return date(month.year + 1, 1, 1)
    return date(month.year, month.month + 1, 1)
