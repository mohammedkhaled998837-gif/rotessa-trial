"""What each kind of care earns over what it costs in pay.

The task cost report prices the delivered care in pay and the task mix says what the care
consisted of. Neither puts the two sides of the same hour together: a kind of care can be the
busiest and still be the one that earns least over what it costs to deliver.

The value is the delivered minutes at the rate the client's contract pays and the cost is the same
minutes at the carer's rate, so the two sides are the same care read twice rather than two different
measures.

All of that care is valued at the contract rate, the part above the funded hours included, so the
figure is above the margin on the bills whenever a cap was passed. The report says by how many hours.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.domain.unfunded_cost import unfunded_minutes
from rotessa.errors import InputError
from rotessa.store import care as care_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TaskMargin:
    """One kind of care, what it earned, what it cost and what it left."""

    task: str
    delivered_minutes: int
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def margin_per_hour_cents(self) -> int | None:
        """What an hour of this kind of care left, or None when none was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return (self.margin_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class TaskMargins:
    """Every kind of care delivered in the window, the thinnest hour first."""

    rows: tuple[TaskMargin, ...]
    #: Care above the funded hours on the bills for the window. It is valued here all the same.
    unfunded_minutes: int = 0

    @property
    def margin_cents(self) -> int:
        return sum(row.margin_cents for row in self.rows)


def task_margins(database: Database, *, start: date, end: date) -> TaskMargins:
    """What each kind of care earned over its pay in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rates = DayRates(database)
    counted: dict[str, list[int]] = {}
    for movement in care_store.care_movements(database, start=start, end=end):
        visit = movement.visit
        delivered = movement.minutes
        if delivered == 0:
            continue
        task = visit.task.strip() or "unspecified"
        running = counted.setdefault(task, [0, 0, 0])
        running[0] += delivered
        if visit.carer_id is not None:
            running[2] += movement.value_at(rates.pay(visit.carer_id, visit.visit_date))
        running[1] += movement.value_at(rates.contract(visit.client_id, visit.visit_date))
    rows = [
        TaskMargin(
            task=task,
            delivered_minutes=minutes,
            billed_cents=billed,
            pay_cents=pay,
        )
        for task, (minutes, billed, pay) in counted.items()
    ]
    return TaskMargins(
        unfunded_minutes=unfunded_minutes(database, start=start, end=end),
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.margin_per_hour_cents is None,
                    row.margin_per_hour_cents or 0,
                    row.task,
                ),
            )
        ),
    )
