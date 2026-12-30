"""What kind of care each carer actually delivers.

The task mix report says what the agency's care consisted of; the skill gap says which
skills the plans ask for and which carers hold them. Neither says who does what, and that
is the question a rota asks when somebody is away: who else can do the medication round,
and who has never done one.

The tasks are read from the visits the carer delivered, in the long shape rather than one
column per task, because the kinds of care are recorded by the agency and not by the
software. Minutes are the booked length of the visit, which is the work the carer was given.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: What a visit with nothing in its task column is called.
NO_TASK = "not recorded"


@dataclass(frozen=True, slots=True)
class CarerTask:
    """One carer's delivered visits of one kind of care."""

    carer_reference: str
    carer_name: str
    task: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class CarerTaskReport:
    """Every carer's tasks, the carer in reference order and the largest task first."""

    rows: tuple[CarerTask, ...]

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def carer_tasks(database: Database, *, start: date, end: date) -> CarerTaskReport:
    """The tasks each carer delivered in the window, longest first within a carer."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[tuple[str, str], list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        if visit.carer_id is None:
            continue
        task = visit.task.strip() or NO_TASK
        entry = counted.setdefault((visit.carer_id, task), [0, 0])
        entry[0] += 1
        entry[1] += visit.duration_minutes
    rows: list[CarerTask] = []
    for (carer_id, task), (visits, minutes) in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerTask(
                carer_reference=carer.reference,
                carer_name=carer.name,
                task=task,
                visits=visits,
                minutes=minutes,
            )
        )
    return CarerTaskReport(
        rows=tuple(sorted(rows, key=lambda row: (row.carer_reference, -row.minutes, row.task)))
    )
