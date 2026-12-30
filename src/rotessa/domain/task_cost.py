"""What each kind of care cost in pay.

The task mix says what the delivered care consisted of and the unit cost says what an hour costs
on average. Neither says which kinds of care are the expensive ones: an hour of personal care and
an hour of a medication round can be paid at very different rates, and the average hides both.

The minutes are the care that reached a client and the pay is those minutes at the rate of the
carer who delivered them, which is the figure the pay run is built from.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TaskCost:
    """One kind of care, the visits that delivered it and what they cost in pay."""

    task: str
    visits: int
    delivered_minutes: int
    pay_cents: int

    @property
    def cost_per_hour_cents(self) -> int | None:
        """What an hour of this kind of care cost in pay, or None when none was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return (self.pay_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class TaskCosts:
    """Every kind of care delivered in the window, the most expensive first."""

    rows: tuple[TaskCost, ...]

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.rows)

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)

    @property
    def cost_per_hour_cents(self) -> int | None:
        if self.delivered_minutes <= 0:
            return None
        return (self.pay_cents * 60) // self.delivered_minutes


def task_costs(database: Database, *, start: date, end: date) -> TaskCosts:
    """What each kind of care delivered in the window cost in pay."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rates: dict[str, int] = {}
    counted: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        task = visit.task.strip() or "unspecified"
        running = counted.setdefault(task, [0, 0, 0])
        running[0] += 1
        running[1] += delivered
        if visit.carer_id is not None:
            rate = rates.get(visit.carer_id)
            if rate is None:
                rate = carer_store.get(database, visit.carer_id).pay_rate_cents
                rates[visit.carer_id] = rate
            running[2] += round(delivered * rate / 60)
    rows = [
        TaskCost(task=task, visits=visits, delivered_minutes=minutes, pay_cents=pay)
        for task, (visits, minutes, pay) in counted.items()
    ]
    return TaskCosts(rows=tuple(sorted(rows, key=lambda row: (-row.pay_cents, row.task))))
