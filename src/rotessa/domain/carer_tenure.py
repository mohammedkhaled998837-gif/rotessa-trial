"""How long each carer has been on the books, and what they did in the window.

The rota says who is working and the pay run says what the work cost. Neither says how long the
person doing it has been here, and that is the number a rota's resilience rests on: a team whose
months are all small is a team that is about to be trained again.

The stay is counted from the day the carer was taken on to the last day of the window, and the
work is the care they delivered in the window, priced at the rate in force on each day. A carer
who has left is kept: their stay is the number the agency is trying to lengthen.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo
from statistics import median

from rotessa.clock import UTC, day_of
from rotessa.domain import payroll
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit

#: Every carer is read, because a leaver is half of what a tenure figure is about.
CARER_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class CarerStay:
    """One carer's stay so far, and the care they delivered in the window."""

    carer_reference: str
    carer_name: str
    status: str
    joined_on: date
    months: int
    delivered_minutes: int
    pay_cents: int


@dataclass(frozen=True, slots=True)
class CarerTenure:
    """Every carer, the longest serving first."""

    rows: tuple[CarerStay, ...]

    @property
    def active(self) -> tuple[CarerStay, ...]:
        return tuple(row for row in self.rows if row.status == str(CarerStatus.ACTIVE))

    @property
    def leavers(self) -> tuple[CarerStay, ...]:
        return tuple(row for row in self.rows if row.status != str(CarerStatus.ACTIVE))

    @property
    def median_months(self) -> int:
        """The middle stay of the carers still on the books."""
        return _median([row.months for row in self.active])

    @property
    def leaver_median_months(self) -> int:
        """The middle stay of the carers who have left."""
        return _median([row.months for row in self.leavers])

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.rows)


def carer_tenure(database: Database, *, start: date, end: date, zone: tzinfo = UTC) -> CarerTenure:
    """How long each carer has been on the books, and the care they delivered."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    delivered: dict[str, list[Visit]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        if visit.carer_id is None:
            continue
        delivered.setdefault(visit.carer_id, []).append(visit)
    rows: list[CarerStay] = []
    for carer in carer_store.list_carers(database):
        visits = delivered.get(carer.id, [])
        joined = day_of(carer.created_at, zone=zone)
        rows.append(
            CarerStay(
                carer_reference=carer.reference,
                carer_name=carer.name,
                status=str(carer.status),
                joined_on=joined,
                months=months_between(joined, end),
                delivered_minutes=sum(visit.minutes_delivered or 0 for visit in visits),
                pay_cents=payroll.pay_for(database, carer, visits) if visits else 0,
            )
        )
    return CarerTenure(rows=tuple(sorted(rows, key=lambda row: (-row.months, row.carer_reference))))


def months_between(start: date, end: date) -> int:
    """Whole months from one day to another, counting a month only when it is complete."""
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(months, 0)


def _median(months: list[int]) -> int:
    """The middle stay of a set of stays, or zero when there are none."""
    if not months:
        return 0
    return round(median(months))
