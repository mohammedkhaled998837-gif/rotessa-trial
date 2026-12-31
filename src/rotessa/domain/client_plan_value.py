"""What each client's plan is worth a week, at the rate their contract pays.

The plan says what care a client is due and the contract says what an hour of it is worth, so the
two together are the value of the week the agency has agreed to deliver. Nothing adds that up per
client: the rota works a week at a time and the invoice works a month at a time.

The figure is the plan as written, not the care delivered. What arrived is a different question,
and the client delivery report answers it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database

#: Every client is read: a client whose plan asks for nothing is worth knowing about.
CLIENT_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class ClientPlanValue:
    """One client's week: what the plan asks for and what it is worth."""

    client_reference: str
    client_name: str
    funder_reference: str
    weekly_minutes: int
    hourly_rate_cents: int

    @property
    def weekly_value_cents(self) -> int:
        """What a week of this plan is worth at the contract's rate."""
        return round_half_away(self.weekly_minutes * self.hourly_rate_cents, 60)


@dataclass(frozen=True, slots=True)
class PlanValueBook:
    """Every client's week, the most valuable first."""

    as_of: date
    rows: tuple[ClientPlanValue, ...]

    @property
    def weekly_minutes(self) -> int:
        return sum(row.weekly_minutes for row in self.rows)

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents for row in self.rows)


def client_plan_value(database: Database, *, as_of: date) -> PlanValueBook:
    """What each client's active plan is worth a week."""
    planned = plan_store.active_planned_minutes_by_client(database)
    rates: dict[str, tuple[str, int]] = {}
    rows: list[ClientPlanValue] = []
    for client in party_store.list_clients(database):
        minutes = planned.get(client.id, 0)
        if minutes <= 0:
            continue
        known = rates.get(client.funder_id)
        if known is None:
            funder = party_store.get_funder(database, client.funder_id)
            known = (
                funder.reference,
                rate_store.rate_on(
                    database,
                    rate_store.FUNDER_SCHEDULE,
                    funder.id,
                    as_of,
                    fallback_cents=funder.hourly_rate_cents,
                ),
            )
            rates[client.funder_id] = known
        rows.append(
            ClientPlanValue(
                client_reference=client.reference,
                client_name=client.name,
                funder_reference=known[0],
                weekly_minutes=minutes,
                hourly_rate_cents=known[1],
            )
        )
    return PlanValueBook(
        as_of=as_of,
        rows=tuple(sorted(rows, key=lambda row: (-row.weekly_value_cents, row.client_reference))),
    )
