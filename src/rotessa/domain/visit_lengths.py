"""The length of the visits an agency actually delivers.

An hourly rate and a plan in hours hide the thing that decides whether the round works:
how long each visit is. A client on four thirty-minute calls a day needs four journeys,
four handovers and four sets of notes; the same hours in two long visits need a fraction
of that. The length of a visit is the unit the office really sells, and this counts it.

The length is the one the visit was booked for, not the minutes somebody stayed, because
that is what the plan sold and what the funder is billed for. The minutes that were
delivered are the short visit report's question, not this one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The length bands, in minutes, as (label, shortest, longest), the last one open ended.
BANDS: tuple[tuple[str, int, int | None], ...] = (
    ("under 30", 0, 29),
    ("30 to 44", 30, 44),
    ("45 to 59", 45, 59),
    ("60 to 89", 60, 89),
    ("90 and over", 90, None),
)


def band_of(minutes: int) -> str:
    """Which length band a visit of this many minutes belongs to."""
    for label, shortest, longest in BANDS:
        if minutes >= shortest and (longest is None or minutes <= longest):
            return label
    return BANDS[0][0]


@dataclass(frozen=True, slots=True)
class LengthBand:
    """One length band, the visits booked at that length, and their hours."""

    band: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class LengthShape:
    """Every band in the window, shortest first, with the empty bands kept."""

    bands: tuple[LengthBand, ...]

    @property
    def visits(self) -> int:
        return sum(band.visits for band in self.bands)

    @property
    def minutes(self) -> int:
        return sum(band.minutes for band in self.bands)

    def share_bp(self, band: LengthBand) -> int:
        """The share of the window's booked minutes this band carries, in basis points."""
        if self.minutes == 0:
            return 0
        return round(band.minutes * 10_000 / self.minutes)


def visit_lengths(database: Database, *, start: date, end: date) -> LengthShape:
    """The completed visits in the window, by the length they were booked for."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits: dict[str, int] = {label: 0 for label, _, _ in BANDS}
    minutes: dict[str, int] = dict.fromkeys(visits, 0)
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        band = band_of(visit.duration_minutes)
        visits[band] += 1
        minutes[band] += visit.duration_minutes
    return LengthShape(
        bands=tuple(
            LengthBand(band=label, visits=visits[label], minutes=minutes[label])
            for label, _, _ in BANDS
        )
    )
