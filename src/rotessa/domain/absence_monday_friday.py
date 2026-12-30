"""The absences that bracket the weekend.

An absence that starts on a Monday and one that ends on a Friday are the shape of a long
weekend: the days either side are booked off and the weekend sits in the middle. Some of them are
real illness and some are not, and a report cannot tell which. What it can do is count them, so a
manager looking at a carer's record sees the pattern rather than six unrelated spells off.

An absence counts when it starts on a Monday or ends on a Friday inside the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database

MONDAY = 0
FRIDAY = 4


@dataclass(frozen=True, slots=True)
class BracketedAbsence:
    """One spell off that starts the week or ends it."""

    carer_reference: str
    kind: str
    starts_on: date
    ends_on: date | None
    starts_week: bool
    ends_week: bool


@dataclass(frozen=True, slots=True)
class AbsenceMondayFriday:
    """Every such absence, the earliest first."""

    rows: tuple[BracketedAbsence, ...]
    absences: int

    @property
    def bracketed(self) -> int:
        return len(self.rows)

    @property
    def both(self) -> int:
        return sum(1 for row in self.rows if row.starts_week and row.ends_week)

    @property
    def share(self) -> float:
        """The percentage of the window's absences that bracket a weekend."""
        if self.absences == 0:
            return 0.0
        return round(100 * self.bracketed / self.absences, 1)


def absence_monday_friday(database: Database, *, start: date, end: date) -> AbsenceMondayFriday:
    """Which absences in the window start on a Monday or end on a Friday."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    absences = absence_store.between(database, start=start, end=end)
    rows: list[BracketedAbsence] = []
    for absence in absences:
        starts_week = absence.starts_on.weekday() == MONDAY
        ends_week = absence.ends_on is not None and absence.ends_on.weekday() == FRIDAY
        if not (starts_week or ends_week):
            continue
        rows.append(
            BracketedAbsence(
                carer_reference=carer_store.get(database, absence.carer_id).reference,
                kind=str(absence.kind),
                starts_on=absence.starts_on,
                ends_on=absence.ends_on,
                starts_week=starts_week,
                ends_week=ends_week,
            )
        )
    rows.sort(key=lambda row: (row.starts_on, row.carer_reference))
    return AbsenceMondayFriday(rows=tuple(rows), absences=len(absences))
