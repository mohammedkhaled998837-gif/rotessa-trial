"""The carers supervised twice on one day.

A carer is supervised once a session at a time. Two on one day is either the same conversation
keyed twice or a second session that was never meant to count. The coverage report then shows the
carer as seen twice as often as they were, the next session falls due early, and the manager's diary
has an appointment that never happened.

A group counts when more than one supervision for one carer falls on the same day inside the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import coerce
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionSameDay:
    """One carer-day with more than one session on it."""

    carer_reference: str
    held_on: date
    sessions: int
    kinds: str
    supervisors: str


@dataclass(frozen=True, slots=True)
class SupervisionSameDayReport:
    """Every such carer-day, the earliest first."""

    rows: tuple[SupervisionSameDay, ...]

    @property
    def days(self) -> int:
        return len(self.rows)

    @property
    def extra_sessions(self) -> int:
        return sum(row.sessions - 1 for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def supervision_same_day(database: Database, *, start: date, end: date) -> SupervisionSameDayReport:
    """Which carer-days carry more than one supervision."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        SupervisionSameDay(
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            held_on=coerce.day(str(row["held_on"]), column="supervisions.held_on"),
            sessions=int(str(row["sessions"])),
            kinds=str(row["kinds"]),
            supervisors=str(row["supervisors"]),
        )
        for row in supervision_store.same_day_twice(database, start=start, end=end)
    ]
    return SupervisionSameDayReport(rows=tuple(rows))
