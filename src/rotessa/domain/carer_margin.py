"""What each carer's delivered care earns over what it costs.

The carer cost report says what a carer's hour costs and the carer hours share says how much of the
rota each one carries. Neither says what a carer's own work earns: a carer on a high rate whose
clients are on a low contract can cost the agency money every week and never appear anywhere.

The value is the delivered minutes at the rate the client's contract pays and the cost is the same
minutes at the carer's rate, so both sides are the same care read twice.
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
class CarerMargin:
    """One carer's delivered care, what it earned and what it cost."""

    carer_reference: str
    carer_name: str
    delivered_minutes: int
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def margin_per_hour_cents(self) -> int | None:
        """What an hour of this carer's work left, or None when none was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return (self.margin_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class CarerMargins:
    """Every carer who delivered care in the window, the thinnest hour first."""

    rows: tuple[CarerMargin, ...]

    @property
    def margin_cents(self) -> int:
        return sum(row.margin_cents for row in self.rows)

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)


def carer_margins(database: Database, *, start: date, end: date) -> CarerMargins:
    """What each carer's delivered care earned over its pay."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    funder_rates: dict[tuple[str, date], int] = {}
    counted: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0 or visit.carer_id is None:
            continue
        running = counted.setdefault(visit.carer_id, [0, 0, 0])
        running[0] += delivered
        running[1] += round(delivered * _funder_rate(database, funder_rates, visit) / 60)
    rows: list[CarerMargin] = []
    for carer_id, (minutes, billed, _) in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerMargin(
                carer_reference=carer.reference,
                carer_name=carer.name,
                delivered_minutes=minutes,
                billed_cents=billed,
                pay_cents=round(minutes * carer.pay_rate_cents / 60),
            )
        )
    return CarerMargins(
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.margin_per_hour_cents is None,
                    row.margin_per_hour_cents or 0,
                    row.carer_reference,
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
