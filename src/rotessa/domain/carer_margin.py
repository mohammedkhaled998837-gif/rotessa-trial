"""What each carer's delivered care earns over what it costs.

The carer cost report says what a carer's hour costs and the carer hours share says how much of the
rota each one carries. Neither says what a carer's own work earns: a carer on a high rate whose
clients are on a low contract can cost the agency money every week and never appear anywhere.

The value is the delivered minutes at the rate the client's contract pays and the cost is the same
minutes at the carer's rate, so both sides are the same care read twice.

All of that care is valued at the contract rate, the part above the funded hours included, so the
figure is above the margin on the bills whenever a cap was passed. The report says by how many hours.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.domain.unfunded_cost import unfunded_minutes
from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.store import care as care_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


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
    #: Care above the funded hours on the bills for the window. It is valued here all the same.
    unfunded_minutes: int = 0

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
    rates = DayRates(database)
    counted: dict[str, list[int]] = {}
    for movement in care_store.care_movements(database, start=start, end=end):
        visit = movement.visit
        delivered = movement.minutes
        if delivered == 0 or visit.carer_id is None:
            continue
        running = counted.setdefault(visit.carer_id, [0, 0, 0])
        running[0] += delivered
        running[1] += movement.value_at(rates.contract(visit.client_id, visit.visit_date))
        running[2] += delivered * rates.pay(visit.carer_id, visit.visit_date)
    rows: list[CarerMargin] = []
    for carer_id, (minutes, billed, pay) in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerMargin(
                carer_reference=carer.reference,
                carer_name=carer.name,
                delivered_minutes=minutes,
                billed_cents=billed,
                pay_cents=round_half_away(pay, 60),
            )
        )
    return CarerMargins(
        unfunded_minutes=unfunded_minutes(database, start=start, end=end),
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.margin_per_hour_cents is None,
                    row.margin_per_hour_cents or 0,
                    row.carer_reference,
                ),
            )
        ),
    )
