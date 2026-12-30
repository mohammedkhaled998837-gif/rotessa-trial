"""Which carers are away now, and for how long they have been away.

The absence days report says how many days a month lost and the absence kind report says what took
them. Neither names the carer away today: a carer off for three weeks changes tomorrow's rota, and
a count of open absences does not say who to cover for.

An absence is open when it has no end date as of the day the report is run; the days run from the
day it started.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Absence


@dataclass(frozen=True, slots=True)
class OpenAbsence:
    """One carer who is away."""

    carer_reference: str
    kind: str
    starts_on: date
    days_away: int
    return_to_work_on: date | None


@dataclass(frozen=True, slots=True)
class AbsenceOpen:
    """Every open absence, the longest first."""

    as_of: date
    rows: tuple[OpenAbsence, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def longest_days(self) -> int:
        return max((row.days_away for row in self.rows), default=0)

    @property
    def no_return_date(self) -> int:
        return sum(1 for row in self.rows if row.return_to_work_on is None)


def absence_open(database: Database, *, as_of: date, lookback_days: int = 730) -> AbsenceOpen:
    """Which carers are away as of a day."""
    records: Sequence[Absence] = absence_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    rows: list[OpenAbsence] = []
    for absence in records:
        if absence.ends_on is not None:
            continue
        rows.append(
            OpenAbsence(
                carer_reference=carer_store.get(database, absence.carer_id).reference,
                kind=str(absence.kind),
                starts_on=absence.starts_on,
                days_away=(as_of - absence.starts_on).days + 1,
                return_to_work_on=absence.return_to_work_on,
            )
        )
    rows.sort(key=lambda row: (-row.days_away, row.carer_reference))
    return AbsenceOpen(as_of=as_of, rows=tuple(rows))
