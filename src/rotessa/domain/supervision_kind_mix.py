"""What the month's supervisions actually were, and how many of them were one-to-ones.

The supervision gap report says how long carers went between supervisions. It does not say what
they were: an appraisal and a one-to-one both count as a supervision, and a month of appraisals is
a month with no practice talked through.

A supervision is read against the month it was held in, and the share is of that month's
supervisions, so a busy month is not read as a better one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision


@dataclass(frozen=True, slots=True)
class SupervisionKindMonth:
    """One month of supervisions by what they were."""

    month_start: date
    supervisions: int
    one_to_one: int
    carers: int

    @property
    def one_to_one_share(self) -> float | None:
        """The share of the month's supervisions that were one-to-ones."""
        if self.supervisions == 0:
            return None
        return self.one_to_one / self.supervisions


@dataclass(frozen=True, slots=True)
class SupervisionKindMix:
    """The months of the window."""

    months: tuple[SupervisionKindMonth, ...]

    @property
    def one_to_one(self) -> int:
        return sum(month.one_to_one for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def supervision_kind_mix(database: Database, *, start: date, end: date) -> SupervisionKindMix:
    """What each month's supervisions were."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[Supervision] = supervision_store.between(database, start=start, end=end)

    months: list[SupervisionKindMonth] = []
    for month in _span(start, end):
        held = [record for record in records if _month_start(record.held_on) == month]
        months.append(
            SupervisionKindMonth(
                month_start=month,
                supervisions=len(held),
                one_to_one=sum(1 for record in held if record.kind is SupervisionKind.ONE_TO_ONE),
                carers=len({record.carer_id for record in held}),
            )
        )
    return SupervisionKindMix(months=tuple(months))
