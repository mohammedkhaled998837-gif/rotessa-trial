"""How big the medicine rounds are, and how many people they touch.

An adherence report counts what happened to the doses; the round is the work itself. Every
dose is a visit that has to land at the right time with a carer who can give it, and the
morning round is the one that decides how the whole day is staffed.

Doses are counted from the prescriptions in force rather than from a day's list, so a
month's figure is the days each medicine was prescribed inside the window, and a medicine
that started halfway through the month contributes only its own days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.time_of_day import BANDS, band_of
from rotessa.errors import InputError
from rotessa.store import medication as med_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RoundBand:
    """One part of the day, the doses it holds and the clients they belong to."""

    band: str
    doses: int
    clients: int
    days: int

    @property
    def doses_a_day_bp(self) -> int:
        """The doses this band holds on an average day, in hundredths, so 350 is 3.5."""
        if self.days == 0:
            return 0
        return round(self.doses * 100 / self.days)


@dataclass(frozen=True, slots=True)
class RoundReport:
    """Every part of the day in the window, in the order the day happens."""

    days: int
    bands: tuple[RoundBand, ...]

    @property
    def doses(self) -> int:
        return sum(band.doses for band in self.bands)


def medication_rounds(database: Database, *, start: date, end: date) -> RoundReport:
    """The doses due in the window, band by band, with the empty bands kept."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days = (end - start).days + 1
    doses: dict[str, int] = {name: 0 for name, _ in BANDS}
    clients: dict[str, set[str]] = {name: set() for name, _ in BANDS}
    for medication in med_store.in_force_between(database, start=start, end=end):
        first = max(medication.starts_on, start)
        last = min(medication.ends_on or end, end)
        if last < first:
            continue
        band = band_of(medication.due_minute)
        doses[band] += (last - first).days + 1
        clients[band].add(medication.client_id)
    return RoundReport(
        days=days,
        bands=tuple(
            RoundBand(
                band=name,
                doses=doses[name],
                clients=len(clients[name]),
                days=days,
            )
            for name, _ in BANDS
        ),
    )
