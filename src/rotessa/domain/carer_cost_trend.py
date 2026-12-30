"""
What an hour of each carer's work cost in pay, month by month. The carer cost report gives
one window per carer and the pay rate trend gives the agency's own month. Neither shows a
carer whose cost is climbing while the agency's average sits still, which is what a rate
change and a heavier round look like together. The pay is the delivered minutes at the
carer's rate in force on each delivery day, which is the way the pay run is built, and the
hours are the same minutes, so the two are one figure read twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import payroll
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class CarerMonthCost:
    """One carer's delivered care and pay in one month."""

    carer_reference: str
    carer_name: str
    month_start: date
    delivered_minutes: int
    pay_cents: int

    @property
    def cost_per_hour_cents(self) -> int | None:
        """What an hour of this carer's work cost in pay, or None when nothing was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return (self.pay_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class CarerCostTrend:
    """Every carer and month with care in it, a carer's months read together."""

    rows: tuple[CarerMonthCost, ...]

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.rows)


def carer_cost_trend(database: Database, *, start: date, end: date) -> CarerCostTrend:
    """What an hour of each carer's work cost, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    by_carer_month: dict[tuple[str, date], list[Visit]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        if visit.carer_id is None or (visit.minutes_delivered or 0) <= 0:
            continue
        key = (visit.carer_id, visit.visit_date.replace(day=1))
        by_carer_month.setdefault(key, []).append(visit)
    rows: list[CarerMonthCost] = []
    carers: dict[str, tuple[str, str]] = {}
    for (carer_id, month), visits in by_carer_month.items():
        carer = carer_store.get(database, carer_id)
        carers[carer_id] = (carer.reference, carer.name)
        rows.append(
            CarerMonthCost(
                carer_reference=carer.reference,
                carer_name=carer.name,
                month_start=month,
                delivered_minutes=sum(visit.minutes_delivered or 0 for visit in visits),
                pay_cents=payroll.pay_for(database, carer, visits),
            )
        )
    return CarerCostTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.carer_reference, row.month_start)))
    )
