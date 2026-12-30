"""The absences that end before they start.

A spell off runs from the first day to the last. One that ends before it starts is a keying
slip: the days it covers come out negative, the absence rate divides by a number that cannot be, and
the rota refuses bookings on days the carer was never away.

An absence counts when it starts in the window and its end date is before its start date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class AbsenceEndingEarly:
    """One spell off whose end runs before its start."""

    absence_id: str
    carer_reference: str
    kind: str
    starts_on: date
    ends_on: date

    @property
    def days_backwards(self) -> int:
        return (self.starts_on - self.ends_on).days


@dataclass(frozen=True, slots=True)
class AbsenceEndsEarly:
    """Every such absence, the earliest first."""

    rows: tuple[AbsenceEndingEarly, ...]
    recorded: int

    @property
    def absences(self) -> int:
        return len(self.rows)


def absence_ends_early(database: Database, *, start: date, end: date) -> AbsenceEndsEarly:
    """Which absences in the window end before they start."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        AbsenceEndingEarly(
            absence_id=str(row["absence_id"]),
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            kind=str(row["kind"]),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
        )
        for row in absence_store.ends_before_it_starts(database, start=start, end=end)
    ]
    recorded = len(absence_store.between(database, start=start, end=end))
    return AbsenceEndsEarly(rows=tuple(rows), recorded=recorded)
