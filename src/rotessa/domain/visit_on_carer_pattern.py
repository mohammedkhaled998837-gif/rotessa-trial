"""The visits booked on a day the carer never works.

The pattern is the carer telling the agency which days they cannot work: a school run, a second
job, a day kept for their own family. A visit assigned on one of those days is a booking the carer
has already said they cannot do, and the first anybody hears of it is the morning it is missed.

A visit counts when it falls in the window, somebody is on it, and its day is a weekday that carer
never works.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.carers import WEEKDAY_NAMES
from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import parties as client_store
from rotessa.store import visit_reports as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitOnPatternDay:
    """One visit booked on a day the carer never works."""

    visit_id: str
    carer_reference: str
    client_reference: str
    visit_date: date
    weekday: str
    note: str


@dataclass(frozen=True, slots=True)
class VisitOnCarerPattern:
    """Every such visit, the earliest first."""

    rows: tuple[VisitOnPatternDay, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def visit_on_carer_pattern(database: Database, *, start: date, end: date) -> VisitOnCarerPattern:
    """Which visits in the window fall on a carer's never-work day."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        VisitOnPatternDay(
            visit_id=str(row["visit_id"]),
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            weekday=WEEKDAY_NAMES[int(str(row["weekday"]))],
            note=str(row["note"]),
        )
        for row in visit_store.on_a_pattern_day(database, start=start, end=end)
    ]
    return VisitOnCarerPattern(rows=tuple(rows))
