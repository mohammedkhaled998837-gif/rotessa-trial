"""Which absences ended without a return to work being recorded.

The return to work report says who was talked to and the absence interview lag says how long that
took. The one nobody arranged sits between them: an absence ended a month ago with no return date
recorded is a carer back on the rota with nothing written down, and a lag report cannot see it.

An absence counts when it ended inside the window and no return to work day is recorded.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Absence


@dataclass(frozen=True, slots=True)
class MissingReturn:
    """One absence that ended with nothing written down."""

    carer_reference: str
    kind: str
    ended_on: date
    days_since: int


@dataclass(frozen=True, slots=True)
class AbsenceNoReturn:
    """Every ended absence with no return recorded, the oldest first."""

    as_of: date
    rows: tuple[MissingReturn, ...]

    @property
    def absences(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def oldest_days(self) -> int:
        return max((row.days_since for row in self.rows), default=0)


def absence_no_return(
    database: Database, *, start: date, end: date, as_of: date | None = None
) -> AbsenceNoReturn:
    """Which absences ended in the window with no return to work recorded."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    run_on = end if as_of is None else as_of
    records: Sequence[Absence] = absence_store.between(database, start=start, end=end)

    rows: list[MissingReturn] = []
    for absence in records:
        ended_on = absence.ends_on
        if ended_on is None or ended_on > run_on or absence.return_to_work_on is not None:
            continue
        rows.append(
            MissingReturn(
                carer_reference=carer_store.get(database, absence.carer_id).reference,
                kind=str(absence.kind),
                ended_on=ended_on,
                days_since=(run_on - ended_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.days_since, row.carer_reference))
    return AbsenceNoReturn(as_of=run_on, rows=tuple(rows))
