"""Care that ends in the window, and the billing that goes with it.

A plan carries a day it ends, and until that day it is a row in a table nobody looks at. The
rota fills the week, the invoice bills it, and the first sign that a client's care is over is a
visit nobody is on.

This reads the end dates ahead of time and prices them: the minutes a week the plan asks for,
at the rate its contract pays, so the answer is what the agency has to replace rather than how
many plans are closing.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.domain.funding import charge_for
from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PlanEnding:
    """One plan that ends on a day, and the week of care it takes with it."""

    client_reference: str
    client_name: str
    version: int
    ends_on: date
    weekly_minutes: int
    weekly_value_cents: int


@dataclass(frozen=True, slots=True)
class PlanEndings:
    """Every plan ending in the window, the soonest first."""

    rows: tuple[PlanEnding, ...]

    @property
    def weekly_minutes(self) -> int:
        return sum(row.weekly_minutes for row in self.rows)

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def plan_endings(database: Database, *, start: date, end: date) -> PlanEndings:
    """The plans whose care ends in the window, priced at what their week was worth."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rates = DayRates(database)
    clients: dict[str, tuple[str, str]] = {}
    rows: list[PlanEnding] = []
    for plan in plan_store.ending_between(database, start=start, end=end):
        if plan.ends_on is None:
            continue
        known = clients.get(plan.client_id)
        if known is None:
            client = party_store.get_client(database, plan.client_id)
            known = (client.reference, client.name)
            clients[plan.client_id] = known
        minutes = plan_store.planned_minutes_per_week(database, plan.id)
        rows.append(
            PlanEnding(
                client_reference=known[0],
                client_name=known[1],
                version=plan.version,
                ends_on=plan.ends_on,
                weekly_minutes=minutes,
                weekly_value_cents=charge_for(
                    minutes, rates.contract(plan.client_id, plan.ends_on)
                ),
            )
        )
    return PlanEndings(
        rows=tuple(sorted(rows, key=lambda row: (row.ends_on, row.client_reference)))
    )
