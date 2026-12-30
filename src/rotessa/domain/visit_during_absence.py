"""Which visits were booked to a carer who was away that day.

The rota is built from the plan and the absence list is kept beside it, so the two can disagree: a
visit left with a carer who went off sick is cover nobody arranged, found out on the day.

A visit counts when it is live in the window, a carer is booked on it, and an absence of that carer
covers the day.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Absence, Visit


@dataclass(frozen=True, slots=True)
class ClashingVisit:
    """One visit booked to a carer who was away."""

    visit_id: str
    carer_reference: str
    visit_date: date
    minutes: int
    absence_kind: str


@dataclass(frozen=True, slots=True)
class VisitDuringAbsence:
    """Every clashing visit, the earliest first."""

    rows: tuple[ClashingVisit, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)


def visit_during_absence(database: Database, *, start: date, end: date) -> VisitDuringAbsence:
    """Which visits are booked to a carer who was away that day."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)
    absences: Sequence[Absence] = absence_store.between(database, start=start, end=end)

    away: dict[str, list[Absence]] = {}
    for absence in absences:
        away.setdefault(absence.carer_id, []).append(absence)

    rows: list[ClashingVisit] = []
    for visit in visits:
        if visit.carer_id is None:
            continue
        for absence in away.get(visit.carer_id, []):
            ends_on = absence.ends_on
            covered = absence.starts_on <= visit.visit_date and (
                ends_on is None or visit.visit_date <= ends_on
            )
            if covered:
                rows.append(
                    ClashingVisit(
                        visit_id=visit.id,
                        carer_reference=carer_store.get(database, visit.carer_id).reference,
                        visit_date=visit.visit_date,
                        minutes=visit.duration_minutes,
                        absence_kind=str(absence.kind),
                    )
                )
                break
    rows.sort(key=lambda row: (row.visit_date, row.carer_reference, row.visit_id))
    return VisitDuringAbsence(rows=tuple(rows))
