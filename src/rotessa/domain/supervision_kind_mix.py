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

from rotessa.domain.timeframe import check_window, month_start, month_starts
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


def supervision_kind_mix(database: Database, *, start: date, end: date) -> SupervisionKindMix:
    """What each month's supervisions were."""
    check_window(start, end)
    records: Sequence[Supervision] = supervision_store.between(database, start=start, end=end)

    months: list[SupervisionKindMonth] = []
    for month in month_starts(start, end):
        held = [record for record in records if month_start(record.held_on) == month]
        months.append(
            SupervisionKindMonth(
                month_start=month,
                supervisions=len(held),
                one_to_one=sum(1 for record in held if record.kind is SupervisionKind.ONE_TO_ONE),
                carers=len({record.carer_id for record in held}),
            )
        )
    return SupervisionKindMix(months=tuple(months))
