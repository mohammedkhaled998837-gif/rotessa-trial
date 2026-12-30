"""What the care looks like across the day, not just across the week.

The weekday report says which days the work lands on. The office also has to staff the
shape of the day itself: the morning that needs three carers at once, the tea round, the
night call nobody wants. A rota that is short in the morning is late every morning, and
the count of visits by the hour is the first thing that shows it.

The band a visit belongs to is the one its window starts in, because that is the visit the
carer has to be there for. A cancelled visit is left out: nobody went, so it says nothing
about the shape of the day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The parts of the day, in the order they happen, with the minute each one starts at.
BANDS: tuple[tuple[str, int], ...] = (
    ("night", 22 * 60),
    ("morning", 7 * 60),
    ("afternoon", 12 * 60),
    ("evening", 17 * 60),
)

#: The states in which the care was somebody's to deliver, so the visit counts as demand.
DEMAND_STATES = (
    VisitState.PLANNED,
    VisitState.ASSIGNED,
    VisitState.IN_PROGRESS,
    VisitState.COMPLETED,
    VisitState.MISSED,
)


def band_of(minute: int) -> str:
    """Which part of the day a window starting at this minute belongs to.

    The bands wrap, so the night is everything from ten at night until seven, including
    the small hours that belong to the same shift.
    """
    if minute >= 22 * 60 or minute < 7 * 60:
        return "night"
    if minute < 12 * 60:
        return "morning"
    if minute < 17 * 60:
        return "afternoon"
    return "evening"


@dataclass(frozen=True, slots=True)
class DayBand:
    """One part of the day, and the care the rota put in it."""

    band: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class DayShape:
    """Every band in the window, in the order the day happens."""

    bands: tuple[DayBand, ...]

    @property
    def minutes(self) -> int:
        return sum(band.minutes for band in self.bands)

    @property
    def visits(self) -> int:
        return sum(band.visits for band in self.bands)

    def share_bp(self, band: DayBand) -> int:
        """The share of the window's care minutes this band carries, in basis points."""
        if self.minutes == 0:
            return 0
        return round(band.minutes * 10_000 / self.minutes)


def time_of_day(database: Database, *, start: date, end: date) -> DayShape:
    """The care in the window, band by band, with the empty bands kept."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits: dict[str, int] = dict.fromkeys((name for name, _ in BANDS), 0)
    minutes: dict[str, int] = dict.fromkeys(visits, 0)
    for visit in visit_store.between(database, start=start, end=end, states=DEMAND_STATES):
        band = band_of(visit.window_start_minute)
        visits[band] += 1
        minutes[band] += visit.duration_minutes
    return DayShape(
        bands=tuple(
            DayBand(band=name, visits=visits[name], minutes=minutes[name]) for name, _ in BANDS
        )
    )
