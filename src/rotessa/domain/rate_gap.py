"""What each contract pays an hour against what an hour of care costs to deliver.

A margin is one number for the business and a unit cost is one number for the care;
neither says which contract is the thin one. This reads them against each other: the
rate a funder's contract pays for an hour, the agency's own cost for an hour of
delivered care, and the gap between them, funder by funder.

The cost side is the agency's, not the contract's. Pay lines name carers rather than
funders, so splitting the pay across contracts would be an allocation rather than a
fact; what is a fact is that every hour costs the agency the same to deliver and not
every contract pays the same for it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.domain.unit_cost import unit_cost
from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.store import care as care_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderRate:
    """One contract's rate for an hour, the care it took, and the gap underneath."""

    funder_reference: str
    hourly_rate_cents: int
    minutes_delivered: int
    cost_per_hour_cents: int

    @property
    def gap_cents(self) -> int:
        """What an hour pays over what it costs, which is negative on a thin contract."""
        return self.hourly_rate_cents - self.cost_per_hour_cents

    @property
    def gap_bp(self) -> int:
        """The gap as a share of the rate, in basis points."""
        if self.hourly_rate_cents <= 0:
            return 0
        return (self.gap_cents * 10_000) // self.hourly_rate_cents


@dataclass(frozen=True, slots=True)
class RateGap:
    """A window's cost of an hour, and every contract that paid for care in it."""

    cost_per_hour_cents: int
    funders: tuple[FunderRate, ...]

    @property
    def thin_contracts(self) -> tuple[FunderRate, ...]:
        """The contracts that pay less than an hour of care costs."""
        return tuple(funder for funder in self.funders if funder.gap_cents < 0)


def rate_gap(database: Database, *, start: date, end: date) -> RateGap:
    """Every funder that took delivery in the window, worst gap first.

    A contract with no delivered care in the window is left out: there is nothing to
    compare its rate with, and a funder that was not billed is not a thin contract,
    it is a quiet one.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    cost_per_hour = unit_cost(database, start=start, end=end).cost_per_hour_cents
    minutes: dict[str, int] = {}
    rates = DayRates(database)
    worth: dict[str, int] = {}
    clients: dict[str, str] = {}
    for movement in care_store.care_movements(database, start=start, end=end):
        visit = movement.visit
        reference = clients.get(visit.client_id)
        if reference is None:
            client = party_store.get_client(database, visit.client_id)
            funder = party_store.get_funder(database, client.funder_id)
            reference = funder.reference
            clients[visit.client_id] = reference
        minutes[reference] = minutes.get(reference, 0) + movement.minutes
        rate = rates.contract(visit.client_id, visit.visit_date)
        worth[reference] = worth.get(reference, 0) + movement.minutes * rate
    funders = tuple(
        sorted(
            (
                FunderRate(
                    funder_reference=reference,
                    hourly_rate_cents=round_half_away(worth[reference], delivered),
                    minutes_delivered=delivered,
                    cost_per_hour_cents=cost_per_hour,
                )
                for reference, delivered in minutes.items()
                if delivered > 0
            ),
            key=lambda funder: (funder.gap_cents, funder.funder_reference),
        )
    )
    return RateGap(cost_per_hour_cents=cost_per_hour, funders=funders)
