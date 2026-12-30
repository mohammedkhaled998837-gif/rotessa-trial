"""What each carer costs, and what an hour of their care came to.

A pay report says what the runs came to and a utilisation report says how many minutes a
carer delivered; together they answer a question neither answers alone, which is which
carers are expensive per hour of care rather than per hour paid. A carer whose visits are
short and far apart costs more per delivered hour than one with a full round, and that is
a rota question rather than a pay one.

Pay and delivery are matched by carer, not by month, because a pay run covers a period
and the care in it is the care that period delivered.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerCost:
    """One carer's pay, the care they delivered, and what an hour of it cost."""

    carer_reference: str
    cost_cents: int
    delivered_minutes: int
    visits: int

    @property
    def cost_per_hour_cents(self) -> int:
        """What an hour of this carer's delivered care cost, in whole cents."""
        if self.delivered_minutes <= 0:
            return 0
        return (self.cost_cents * 60) // self.delivered_minutes


def carer_cost(database: Database, *, start: date, end: date) -> list[CarerCost]:
    """Every carer who was paid or delivered care in the window, dearest hour first.

    A carer with pay and no delivery is kept: that is a carer who was paid for a period
    they did not work, which is the row somebody wants to see rather than a zero to hide.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    cost: dict[str, int] = {}
    for line in pay_line_store.pay_movements(database, start=start, end=end):
        cost[line.carer_id] = cost.get(line.carer_id, 0) + line.amount_cents
    delivered: dict[str, list[int]] = {}
    for visit in visit_store.completed_between(database, start=start, end=end):
        if visit.carer_id is None:
            continue
        entry = delivered.setdefault(visit.carer_id, [0, 0])
        entry[0] += (
            visit.minutes_delivered
            if visit.minutes_delivered is not None
            else visit.duration_minutes
        )
        entry[1] += 1
    rows: list[CarerCost] = []
    for carer_id in sorted(set(cost) | set(delivered)):
        carer = carer_store.get(database, carer_id)
        minutes, visits = delivered.get(carer_id, [0, 0])
        rows.append(
            CarerCost(
                carer_reference=carer.reference,
                cost_cents=cost.get(carer_id, 0),
                delivered_minutes=minutes,
                visits=visits,
            )
        )
    return sorted(rows, key=lambda row: (-row.cost_per_hour_cents, row.carer_reference))
