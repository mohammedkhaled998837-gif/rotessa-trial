"""What a visit is worth against what it costs, by how long it is.

The visit length report counts the visits by their booked length and the margin reports give
one figure for the agency. Neither says which length of visit pays: a fifteen minute call
carries the same journey and the same handover as an hour, and the funder's rate per hour
does not know that.

The value is the booked minutes at the funder's hourly rate and the cost is the same minutes
at the carer's, so the difference is what a visit of that length leaves before anything else
is paid for. The bands are the ones the length report uses, read shortest first.

The booked time of every completed visit is valued, the part above the funded hours included. The
report says how many hours on the bills nobody pays for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.domain.funding import charge_for
from rotessa.domain.unfunded_cost import unfunded_minutes
from rotessa.domain.visit_lengths import BANDS, band_of
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class BandValue:
    """One length band: the visits in it, what they billed and what they cost."""

    band: str
    visits: int
    minutes: int
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def margin_per_hour_cents(self) -> int:
        """What an hour of care in this band left, in pay terms."""
        if self.minutes <= 0:
            return 0
        return (self.margin_cents * 60) // self.minutes


@dataclass(frozen=True, slots=True)
class VisitValueReport:
    """Every band in the window, shortest first, with the empty bands kept."""

    bands: tuple[BandValue, ...]
    #: Care above the funded hours on the bills for the window. It is valued here all the same.
    unfunded_minutes: int = 0

    @property
    def visits(self) -> int:
        return sum(band.visits for band in self.bands)

    @property
    def margin_cents(self) -> int:
        return sum(band.margin_cents for band in self.bands)


def visit_value(database: Database, *, start: date, end: date) -> VisitValueReport:
    """What the completed visits in the window were worth, band by band."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {label: [0, 0, 0, 0] for label, _, _ in BANDS}
    rates = DayRates(database)
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        entry = counted[band_of(visit.duration_minutes)]
        entry[0] += 1
        entry[1] += visit.duration_minutes
        contract = rates.contract(visit.client_id, visit.visit_date)
        entry[2] += charge_for(visit.duration_minutes, contract)
        if visit.carer_id is not None:
            pay = rates.pay(visit.carer_id, visit.visit_date)
            entry[3] += charge_for(visit.duration_minutes, pay)
    return VisitValueReport(
        unfunded_minutes=unfunded_minutes(database, start=start, end=end),
        bands=tuple(
            BandValue(
                band=label,
                visits=counted[label][0],
                minutes=counted[label][1],
                billed_cents=counted[label][2],
                pay_cents=counted[label][3],
            )
            for label, _, _ in BANDS
        ),
    )
