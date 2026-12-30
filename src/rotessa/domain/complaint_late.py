"""Which complaints were answered late, and how many days past the target they were.

The complaint response report gives a month's average and the unanswered report names the ones with
no answer at all. Neither names the complaint answered on day forty: an average of nine days hides
it, and it is the one a commissioner asks about by date.

A complaint is late when its answer came more than the target days after it was received, and the
days over are counted from the target.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint

#: The days a complaint is allowed before its answer counts as late.
DEFAULT_TARGET_DAYS = 28


@dataclass(frozen=True, slots=True)
class LateComplaint:
    """One complaint answered past the target."""

    reference: str
    received_on: date
    answered_on: date
    days_taken: int
    days_over: int


@dataclass(frozen=True, slots=True)
class ComplaintLate:
    """Every late complaint, the latest answer first."""

    target_days: int
    answered: int
    rows: tuple[LateComplaint, ...]

    @property
    def late(self) -> int:
        return len(self.rows)

    @property
    def worst_days_over(self) -> int:
        return max((row.days_over for row in self.rows), default=0)

    @property
    def share(self) -> float | None:
        """The share of answered complaints that came late."""
        if self.answered == 0:
            return None
        return self.late / self.answered


def complaint_late(
    database: Database,
    *,
    start: date,
    end: date,
    target_days: int = DEFAULT_TARGET_DAYS,
) -> ComplaintLate:
    """Which complaints received in the window were answered past the target."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    if target_days < 0:
        raise InputError(
            "the target cannot be negative",
            context={"field": "target_days", "value": str(target_days)},
        )
    records: Sequence[Complaint] = complaint_store.between(database, start=start, end=end)

    answered = 0
    rows: list[LateComplaint] = []
    for complaint in records:
        answered_on = complaint.responded_on
        if answered_on is None:
            continue
        answered += 1
        taken = (answered_on - complaint.received_on).days
        if taken <= target_days:
            continue
        rows.append(
            LateComplaint(
                reference=complaint.reference,
                received_on=complaint.received_on,
                answered_on=answered_on,
                days_taken=taken,
                days_over=taken - target_days,
            )
        )
    rows.sort(key=lambda row: (-row.days_over, row.reference))
    return ComplaintLate(target_days=target_days, answered=answered, rows=tuple(rows))
