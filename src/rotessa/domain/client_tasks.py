"""What each client's care actually consisted of.

The client delivery report says whether a client got the visits their plan asks for; it does
not say what happened in them. A client whose package is mostly personal care and one whose
package is mostly company are the same number of hours and different work, and the office
staffs them differently.

The tasks are read from the delivered visits, in the long shape, because the kinds of care
are the agency's own. Minutes are the booked length of the visit, which is the work the
plan sold and the funder was billed for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: What a visit with nothing in its task column is called.
NO_TASK = "not recorded"


@dataclass(frozen=True, slots=True)
class ClientTask:
    """One client's delivered visits of one kind of care."""

    client_reference: str
    client_name: str
    task: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class ClientTaskReport:
    """Every client's tasks, the client in reference order and the largest task first."""

    rows: tuple[ClientTask, ...]

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def client_tasks(database: Database, *, start: date, end: date) -> ClientTaskReport:
    """The kinds of care each client received, longest first within a client."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[tuple[str, str], list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        task = visit.task.strip() or NO_TASK
        entry = counted.setdefault((visit.client_id, task), [0, 0])
        entry[0] += 1
        entry[1] += visit.duration_minutes
    rows: list[ClientTask] = []
    for (client_id, task), (visits, minutes) in counted.items():
        client = client_store.get_client(database, client_id)
        rows.append(
            ClientTask(
                client_reference=client.reference,
                client_name=client.name,
                task=task,
                visits=visits,
                minutes=minutes,
            )
        )
    return ClientTaskReport(
        rows=tuple(sorted(rows, key=lambda row: (row.client_reference, -row.minutes, row.task)))
    )
