"""The certificates that fall due soon, one carer at a time.

A course report counts how many carers are current on each course; a supervisor needs the
list: who is due, on which course, and on what day, because that is what gets diarised and
booked. The window is the next few weeks, which is the notice a course needs to be arranged.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain import training as training_service
from rotessa.errors import InputError
from rotessa.store.database import Database

#: The notice a course needs to be arranged, in days, when none is asked for.
DEFAULT_DAYS = 30


@dataclass(frozen=True, slots=True)
class Renewal:
    """One certificate falling due, the day it does, and the days it has left."""

    carer_reference: str
    carer_name: str
    course: str
    expires_on: date
    days_left: int


def training_renewals(
    database: Database, *, as_of: date, days: int = DEFAULT_DAYS
) -> list[Renewal]:
    """Every certificate that lapses in the next ``days`` days, soonest first.

    A certificate that has already lapsed is not a renewal, it is a gap, and the training
    report is where it belongs: this list is what can still be booked in time.
    """
    if days < 0:
        raise InputError("days cannot be negative", context={"field": "days", "value": str(days)})
    horizon = as_of + timedelta(days=days)
    rows: list[Renewal] = []
    for cell in training_service.matrix(database, as_of=as_of):
        if cell.state != "expiring" or cell.expires_on is None:
            continue
        if cell.expires_on > horizon:
            continue
        rows.append(
            Renewal(
                carer_reference=cell.carer_reference,
                carer_name=cell.carer_name,
                course=str(cell.course),
                expires_on=cell.expires_on,
                days_left=(cell.expires_on - as_of).days,
            )
        )
    return sorted(rows, key=lambda row: (row.expires_on, row.carer_reference, row.course))
