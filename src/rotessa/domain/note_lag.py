"""How long after a visit the note about it was written.

The notes report says which visits have nothing written about them. It says nothing about the ones
that do, and a note typed a week later is a note written from memory: the detail that mattered has
gone, and the record says the visit was fine.

The lag is counted from the visit's own day to the day its first note was recorded, so a visit
noted on the same day is zero and one noted the next morning is one. A visit with no note has no
lag and is counted apart, because a missing note is a different problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo
from statistics import median

from rotessa.clock import UTC, day_of
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import notes as note_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: A note written within this many days of the visit is still the visit's own record.
PROMPT_DAYS = 1


@dataclass(frozen=True, slots=True)
class CarerNoteLag:
    """One carer's completed visits, the notes on them and how late they were written."""

    carer_reference: str
    carer_name: str
    visits: int
    noted: int
    same_day: int
    lag_days: tuple[int, ...]

    @property
    def missing(self) -> int:
        """Visits with nothing written about them."""
        return self.visits - self.noted

    @property
    def late(self) -> int:
        """Visits whose first note was written later than a prompt note."""
        return sum(1 for days in self.lag_days if days > PROMPT_DAYS)

    @property
    def median_days(self) -> int | None:
        """The middle lag of the notes that were written, or None when none was."""
        if not self.lag_days:
            return None
        return round(median(self.lag_days))

    @property
    def worst_days(self) -> int | None:
        """The longest wait before a note was written, or None when none was."""
        return max(self.lag_days) if self.lag_days else None


@dataclass(frozen=True, slots=True)
class NoteLag:
    """Every carer with completed visits in the window, the latest notes first."""

    rows: tuple[CarerNoteLag, ...]

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.rows)

    @property
    def late(self) -> int:
        return sum(row.late for row in self.rows)

    @property
    def missing(self) -> int:
        return sum(row.missing for row in self.rows)


def note_lag(database: Database, *, start: date, end: date, zone: tzinfo = UTC) -> NoteLag:
    """How long after each carer's visits their notes were written."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    notes = note_store.for_visits_between(database, start=start, end=end)
    counted: dict[str, int] = {}
    noted: dict[str, int] = {}
    same_day: dict[str, int] = {}
    lags: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        if visit.carer_id is None:
            continue
        counted[visit.carer_id] = counted.get(visit.carer_id, 0) + 1
        written = notes.get(visit.id)
        if not written:
            continue
        first = day_of(min(note.recorded_at for note in written), zone=zone)
        days = max((first - visit.visit_date).days, 0)
        noted[visit.carer_id] = noted.get(visit.carer_id, 0) + 1
        if days == 0:
            same_day[visit.carer_id] = same_day.get(visit.carer_id, 0) + 1
        lags.setdefault(visit.carer_id, []).append(days)
    rows: list[CarerNoteLag] = []
    for carer_id, visits in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerNoteLag(
                carer_reference=carer.reference,
                carer_name=carer.name,
                visits=visits,
                noted=noted.get(carer_id, 0),
                same_day=same_day.get(carer_id, 0),
                lag_days=tuple(lags.get(carer_id, [])),
            )
        )
    return NoteLag(
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (-(row.worst_days or 0), -row.missing, row.carer_reference),
            )
        )
    )
