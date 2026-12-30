"""What each kind of care earns over what it costs in pay.

The task cost report prices the delivered care in pay and the task mix says what the care
consisted of. Neither puts the two sides of the same hour together: a kind of care can be the
busiest and still be the one that earns least over what it costs to deliver.

The value is the delivered minutes at the rate the client's contract pays and the cost is the same
minutes at the carer's rate, so the two sides are the same care read twice rather than two different
measures.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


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
    carer_rates: dict[str, int] = {}
    client_rates: dict[tuple[str, date], int] = {}
    counted: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        task = visit.task.strip() or "unspecified"
        running = counted.setdefault(task, [0, 0, 0])
        running[0] += delivered
        if visit.carer_id is not None:
            rate = carer_rates.get(visit.carer_id)
            if rate is None:
                rate = carer_store.get(database, visit.carer_id).pay_rate_cents
                carer_rates[visit.carer_id] = rate
            running[2] += round(delivered * rate / 60)
        running[1] += round(delivered * _funder_rate(database, client_rates, visit) / 60)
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
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.margin_per_hour_cents is None,
                    row.margin_per_hour_cents or 0,
                    row.task,
                ),
            )
        )
    )


def _funder_rate(database: Database, known: dict[tuple[str, date], int], visit: Visit) -> int:
    """The rate the client's contract pays on the visit's day, read once per client and day."""
    key = (visit.client_id, visit.visit_date)
    rate = known.get(key)
    if rate is None:
        client = party_store.get_client(database, visit.client_id)
        funder = party_store.get_funder(database, client.funder_id)
        rate = rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            funder.id,
            visit.visit_date,
            fallback_cents=funder.hourly_rate_cents,
        )
        known[key] = rate
    return rate
