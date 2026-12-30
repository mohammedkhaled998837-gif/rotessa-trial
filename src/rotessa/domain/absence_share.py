"""How much of the team's absence one carer accounts for.

The absence rate report compares a carer with their own roster, which is the fair comparison
and the one a manager uses. The share is the other question a review asks: whether the days
lost are spread across the team or sitting with two people, because two people with a bad year
is a conversation and twelve is a rota that is too tight.

The days are the days of the window each absence covered, so a stretch that started before the
window is counted for the part inside it, and the share is of the team's own total rather than
of the calendar.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerAbsenceDays:
    """One carer's days lost in the window."""

    carer_reference: str
    carer_name: str
    days: int


@dataclass(frozen=True, slots=True)
class AbsenceShare:
    """A window's absence days by carer, the most days first."""

    carers: tuple[CarerAbsenceDays, ...]

    @property
    def days(self) -> int:
        return sum(row.days for row in self.carers)

    def share_bp(self, carer: CarerAbsenceDays) -> int:
        """The share of the team's days lost this carer accounts for, in basis points."""
        if self.days == 0:
            return 0
        return round(carer.days * 10_000 / self.days)


def absence_share(database: Database, *, start: date, end: date) -> AbsenceShare:
    """Each carer's days lost and their share of the team's, the most first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    lost: dict[str, int] = {}
    for absence in absence_store.between(database, start=start, end=end):
        first = max(absence.starts_on, start)
        last = min(absence.ends_on or end, end)
        if last < first:
            continue
        lost[absence.carer_id] = lost.get(absence.carer_id, 0) + (last - first).days + 1
    rows: list[CarerAbsenceDays] = []
    for carer_id, days in lost.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerAbsenceDays(
                carer_reference=carer.reference,
                carer_name=carer.name,
                days=days,
            )
        )
    return AbsenceShare(
        carers=tuple(sorted(rows, key=lambda row: (-row.days, row.carer_reference)))
    )
