"""What the planned care is worth a week, by the kind of care it is.

The plan mix says what the active plans ask for in visits and the client plan value says what each
client's week is worth. Neither says which kinds of care the money is in, and that is the question a
contract is renegotiated with: an hour of personal care and an hour of a medication round are
planned in the same table and paid for at the same rate, and the book's shape is still not the same.

The value is the plan as written, at the rate the client's contract pays, so it is the week the
agency has agreed to deliver rather than the week it delivered.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class TaskValue:
    """One kind of planned care, the week it takes and what it is worth."""

    task: str
    clients: int
    weekly_minutes: int
    weekly_value_cents: int

    @property
    def value_per_hour_cents(self) -> int | None:
        """What an hour of this kind of planned care is worth, or None when none is planned."""
        if self.weekly_minutes <= 0:
            return None
        return (self.weekly_value_cents * 60) // self.weekly_minutes


@dataclass(frozen=True, slots=True)
class PlanTaskValue:
    """Every kind of planned care, the most valuable first."""

    as_of: date
    rows: tuple[TaskValue, ...]

    @property
    def weekly_minutes(self) -> int:
        return sum(row.weekly_minutes for row in self.rows)

    @property
    def weekly_value_cents(self) -> int:
        return sum(row.weekly_value_cents for row in self.rows)


def plan_task_value(database: Database, *, as_of: date) -> PlanTaskValue:
    """What each kind of planned care is worth a week."""
    rates: dict[str, int] = {}
    minutes: dict[str, int] = {}
    value: dict[str, int] = {}
    clients: dict[str, set[str]] = {}
    for client_id, task, planned in plan_store.active_plan_lines(database):
        rate = rates.get(client_id)
        if rate is None:
            client = party_store.get_client(database, client_id)
            funder = party_store.get_funder(database, client.funder_id)
            rate = rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                as_of,
                fallback_cents=funder.hourly_rate_cents,
            )
            rates[client_id] = rate
        key = task.strip() or "unspecified"
        minutes[key] = minutes.get(key, 0) + planned
        value[key] = value.get(key, 0) + round_half_away(planned * rate, 60)
        clients.setdefault(key, set()).add(client_id)
    rows = [
        TaskValue(
            task=task,
            clients=len(clients[task]),
            weekly_minutes=planned,
            weekly_value_cents=value[task],
        )
        for task, planned in minutes.items()
    ]
    return PlanTaskValue(
        as_of=as_of,
        rows=tuple(sorted(rows, key=lambda row: (-row.weekly_value_cents, row.task))),
    )
