"""The doses that fell due on a day and nobody answered for.

An adherence report counts a period and gives a share; a share is what a review reads and
not what a carer can act on. The gaps are the doses themselves: which client, which
medicine, and at what time of day nobody said what happened. They are read for one day
because that is when somebody can still go and look.

A dose is only a gap once its time has passed: a dose due at eight in the evening is not
missing at noon, it is not due yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import medication as medication_service
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DoseGap:
    """One dose nobody answered for, and the minute of the day it fell due."""

    client_reference: str
    medication: str
    due_minute: int

    @property
    def due_at(self) -> str:
        """The time of day the dose was due, as a clock reads it."""
        return f"{self.due_minute // 60:02d}:{self.due_minute % 60:02d}"


def medication_gaps(
    database: Database, *, on: date, as_of_minute: int | None = None
) -> list[DoseGap]:
    """Every dose due on the day that has no answer recorded, earliest first.

    ``as_of_minute`` is how far into the day the question is being asked; left out, the
    whole day is read, which is what a review at the end of the day wants.
    """
    rows: list[DoseGap] = []
    for dose in medication_service.unrecorded(database, on=on):
        if as_of_minute is not None and dose.due_minute > as_of_minute:
            continue
        rows.append(
            DoseGap(
                client_reference=dose.client_reference,
                medication=dose.medication.name,
                due_minute=dose.due_minute,
            )
        )
    return sorted(rows, key=lambda row: (row.due_minute, row.client_reference, row.medication))
