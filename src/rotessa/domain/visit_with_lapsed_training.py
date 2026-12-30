"""The visits delivered by a carer whose training had run out that day.

Training carries an expiry, and the expiry is the date the agency says the carer is still
competent to do the thing. A visit delivered after that date is care given by somebody the records
say is out of date: the rota cannot see it, the training reports only say the certificate lapsed,
and nobody joins the two up.

A visit counts when it was delivered in the window and, for at least one course the carer holds, the
record in force on that day had already expired.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import parties as client_store
from rotessa.store import trainings as training_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Training


@dataclass(frozen=True, slots=True)
class VisitWithLapsedTraining:
    """One delivered visit and the course that had run out."""

    visit_id: str
    carer_reference: str
    client_reference: str
    visit_date: date
    course: str
    expired_on: date
    days_lapsed: int


@dataclass(frozen=True, slots=True)
class VisitWithLapsedTrainingReport:
    """Every such visit and course, the earliest first."""

    rows: tuple[VisitWithLapsedTraining, ...]
    visits: int

    @property
    def lapses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def _in_force(records: list[Training], day_on: date) -> Training | None:
    """The record for one course that was in force on a day, if any."""
    best: Training | None = None
    for record in records:
        if record.completed_on > day_on:
            continue
        if best is None or record.completed_on > best.completed_on:
            best = record
    return best


def visit_with_lapsed_training(
    database: Database, *, start: date, end: date
) -> VisitWithLapsedTrainingReport:
    """Which delivered visits ran on training that had already expired."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits = visit_store.completed_between(database, start=start, end=end)
    by_carer: dict[str, dict[str, list[Training]]] = {}
    rows: list[VisitWithLapsedTraining] = []
    for visit in visits:
        if visit.carer_id is None:
            continue
        courses = by_carer.get(visit.carer_id)
        if courses is None:
            courses = {}
            for entry in training_store.for_carer(database, visit.carer_id):
                courses.setdefault(str(entry.course), []).append(entry)
            by_carer[visit.carer_id] = courses
        carer_reference = carer_store.get(database, visit.carer_id).reference
        client_reference = client_store.get_client(database, visit.client_id).reference
        for course, records in sorted(courses.items()):
            record = _in_force(records, visit.visit_date)
            if record is None or record.expires_on is None:
                continue
            if record.expires_on >= visit.visit_date:
                continue
            rows.append(
                VisitWithLapsedTraining(
                    visit_id=visit.id,
                    carer_reference=carer_reference,
                    client_reference=client_reference,
                    visit_date=visit.visit_date,
                    course=course,
                    expired_on=record.expires_on,
                    days_lapsed=(visit.visit_date - record.expires_on).days,
                )
            )
    rows.sort(key=lambda row: (row.visit_date, row.carer_reference, row.course))
    return VisitWithLapsedTrainingReport(rows=tuple(rows), visits=len(visits))
