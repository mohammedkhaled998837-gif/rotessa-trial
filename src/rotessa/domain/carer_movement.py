"""
Who joined the team, month by month, and how big the team was. The carer tenure report says
how long each carer has stayed and the utilisation report says how much of the contracted
week the team is working. Neither says whether the team is growing: a month that took on
four carers and lost five looks the same as a month that did nothing. A carer joins on the
day the record was created, which is a date the agency has. There is no date a carer left,
only the status, so the leavers are counted as a figure of today rather than a month: the
report says which month each carer joined and how many were on the books at each month end.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo

from rotessa.clock import UTC, day_of
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store.database import Database

#: Every carer is read: the team is the whole list, not the ones who are still active.
CARER_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class MovementMonth:
    """One month's joiners and the team at its end."""

    month_start: date
    joined: int
    on_books: int


@dataclass(frozen=True, slots=True)
class CarerMovement:
    """Every month in the window, earliest first, with the quiet months kept."""

    rows: tuple[MovementMonth, ...]
    active: int
    inactive: int

    @property
    def joined(self) -> int:
        return sum(row.joined for row in self.rows)


def carer_movement(
    database: Database, *, start: date, end: date, zone: tzinfo = UTC
) -> CarerMovement:
    """Who joined in each month of the window and how big the team was at its end."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    carers = carer_store.list_carers(database)
    joined_on = [day_of(carer.created_at, zone=zone) for carer in carers]
    active = sum(1 for carer in carers if carer.status is CarerStatus.ACTIVE)
    rows: list[MovementMonth] = []
    month = start.replace(day=1)
    while month <= end:
        month_end = _month_end(month)
        rows.append(
            MovementMonth(
                month_start=month,
                joined=sum(1 for day in joined_on if month <= day <= month_end),
                on_books=sum(1 for day in joined_on if day <= month_end),
            )
        )
        month = _next_month(month)
    return CarerMovement(rows=tuple(rows), active=active, inactive=len(carers) - active)


def _month_end(month: date) -> date:
    """The last day of the month a month start belongs to."""
    following = _next_month(month)
    return following.fromordinal(following.toordinal() - 1)


def _next_month(month: date) -> date:
    """The first day of the month after the one given."""
    if month.month == 12:
        return date(month.year + 1, 1, 1)
    return date(month.year, month.month + 1, 1)
