"""
What care the agency won in the window, and what it is worth a week. The client movement
report says who is on the books month by month and the plan churn report says how often a
plan is rewritten. Neither says what the agency actually won: a plan that starts is either a
new client or a rewritten version of one it already had, and only the first is business. A
client whose earliest plan starts inside the window is new. The value is that plan's week at
the contract's rate, so the figure is what the win is worth rather than what it billed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WonClient:
    """One client the agency won, and the week it won with them."""

    client_reference: str
    client_name: str
    funder_reference: str
    starts_on: date
    weekly_minutes: int
    weekly_value_cents: int


@dataclass(frozen=True, slots=True)
class NewBusiness:
    """Every client won in the window, the most valuable first."""

    rewrites: int
    rows: tuple[WonClient, ...]

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def weekly_minutes(self) -> int:
        return sum(row.weekly_minutes for row in self.rows)

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents for row in self.rows)


def new_business(database: Database, *, start: date, end: date) -> NewBusiness:
    """The clients whose care first started in the window, and what their week is worth."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    first_started = {
        client: span[0]
        for client, span in (
            (client, (starts_on, ends_on))
            for client, starts_on, ends_on in plan_store.plan_spans(database)
        )
    }
    rates: dict[str, int] = {}
    rows: list[WonClient] = []
    rewrites = 0
    for plan in plan_store.plans_starting_between(database, start=start, end=end):
        if first_started.get(plan.client_id) != plan.starts_on:
            rewrites += 1
            continue
        client = party_store.get_client(database, plan.client_id)
        rate = rates.get(client.funder_id)
        if rate is None:
            funder = party_store.get_funder(database, client.funder_id)
            rate = rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                plan.starts_on,
                fallback_cents=funder.hourly_rate_cents,
            )
            rates[client.funder_id] = rate
        minutes = plan_store.planned_minutes_per_week(database, plan.id)
        rows.append(
            WonClient(
                client_reference=client.reference,
                client_name=client.name,
                funder_reference=funder.reference,
                starts_on=plan.starts_on,
                weekly_minutes=minutes,
                weekly_value_cents=round_half_away(minutes * rate, 60),
            )
        )
    return NewBusiness(
        rewrites=rewrites,
        rows=tuple(sorted(rows, key=lambda row: (-row.weekly_value_cents, row.client_reference))),
    )
