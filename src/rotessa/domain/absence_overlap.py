"""The carers with two absences covering the same days.

A carer is away once at a time. Two spells that overlap are a record keyed twice, or an open spell
nobody closed before the next one started. Either way the absence rate counts those days twice, the
return to work interview comes due against the wrong spell, and the rota refuses a booking that was
never the problem.

A pair counts when both absences belong to one carer and their days share at least one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OverlappingAbsence:
    """One pair of spells that cover the same days."""

    carer_reference: str
    first_kind: str
    first_start: date
    first_end: date | None
    second_kind: str
    second_start: date
    second_end: date | None


@dataclass(frozen=True, slots=True)
class AbsenceOverlap:
    """Every such pair, by carer."""

    rows: tuple[OverlappingAbsence, ...]

    @property
    def pairs(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def _open_as(day: date | None) -> date | None:
    """An open spell reads as no end date rather than a sentinel."""
    return None if day is not None and day.year == 9999 else day


def absence_overlap(database: Database) -> AbsenceOverlap:
    """Which absences for one carer cover overlapping days."""
    rows = [
        OverlappingAbsence(
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            first_kind=str(row["first_kind"]),
            first_start=date.fromisoformat(str(row["first_start"])),
            first_end=_open_as(date.fromisoformat(str(row["first_end"]))),
            second_kind=str(row["second_kind"]),
            second_start=date.fromisoformat(str(row["second_start"])),
            second_end=_open_as(date.fromisoformat(str(row["second_end"]))),
        )
        for row in absence_store.overlapping(database)
    ]
    return AbsenceOverlap(rows=tuple(rows))
