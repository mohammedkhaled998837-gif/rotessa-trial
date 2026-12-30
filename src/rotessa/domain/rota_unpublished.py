"""The weeks of rota the carers were never sent.

Publishing a week is the step that tells the carers what they are doing. Until it happens the
rota exists in the office and nowhere else, and the reports that read the diary read it as
covered. Nothing counts the weeks still waiting, so a fortnight can go out with nobody told and
the file looks ready.

A week counts when it has visits in it, it has not been published, and its start is on or after the
week the report is run in.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import publications as publication_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

DEFAULT_WEEKS = 4


@dataclass(frozen=True, slots=True)
class UnpublishedWeek:
    """One week of rota nobody has been sent."""

    week_start: date
    week_end: date
    visits: int
    unassigned: int


@dataclass(frozen=True, slots=True)
class RotaUnpublished:
    """Every unpublished week ahead, the soonest first."""

    rows: tuple[UnpublishedWeek, ...]

    @property
    def weeks(self) -> int:
        return len(self.rows)

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.rows)


def rota_unpublished(
    database: Database, *, as_of: date, weeks: int = DEFAULT_WEEKS
) -> RotaUnpublished:
    """Which of the next weeks have visits but no publication."""
    if weeks < 1:
        raise InputError("a horizon is at least one week", context={"weeks": str(weeks)})
    first = as_of - timedelta(days=as_of.weekday())
    rows: list[UnpublishedWeek] = []
    for index in range(weeks):
        start = first + timedelta(weeks=index)
        end = start + timedelta(days=6)
        if publication_store.for_week(database, start) is not None:
            continue
        visits = [
            visit
            for visit in visit_store.between(database, start=start, end=end)
            if visit.state is not VisitState.CANCELLED
        ]
        if not visits:
            continue
        rows.append(
            UnpublishedWeek(
                week_start=start,
                week_end=end,
                visits=len(visits),
                unassigned=sum(1 for visit in visits if visit.carer_id is None),
            )
        )
    return RotaUnpublished(rows=tuple(rows))
