"""What a visit is worth against what it costs, by how long it is.

The visit length report counts the visits by their booked length and the margin reports give
one figure for the agency. Neither says which length of visit pays: a fifteen minute call
carries the same journey and the same handover as an hour, and the funder's rate per hour
does not know that.

The value is the booked minutes at the funder's hourly rate and the cost is the same minutes
at the carer's, so the difference is what a visit of that length leaves before anything else
is paid for. The bands are the ones the length report uses, read shortest first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.visit_lengths import BANDS, band_of
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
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
    carer_rates: dict[str, int] = {}
    client_funders: dict[str, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        entry = counted[band_of(visit.duration_minutes)]
        entry[0] += 1
        entry[1] += visit.duration_minutes
        funder_rate = client_funders.get(visit.client_id)
        if funder_rate is None:
            client = party_store.get_client(database, visit.client_id)
            funder_rate = party_store.get_funder(database, client.funder_id).hourly_rate_cents
            client_funders[visit.client_id] = funder_rate
        carer_rate = 0
        if visit.carer_id is not None:
            known = carer_rates.get(visit.carer_id)
            if known is None:
                known = carer_store.get(database, visit.carer_id).pay_rate_cents
                carer_rates[visit.carer_id] = known
            carer_rate = known
        entry[2] += round(visit.duration_minutes * funder_rate / 60)
        entry[3] += round(visit.duration_minutes * carer_rate / 60)
    return VisitValueReport(
        bands=tuple(
            BandValue(
                band=label,
                visits=counted[label][0],
                minutes=counted[label][1],
                billed_cents=counted[label][2],
                pay_cents=counted[label][3],
            )
            for label, _, _ in BANDS
        )
    )
