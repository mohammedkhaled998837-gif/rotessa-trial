"""Which complaints were never answered, and how long they have been waiting.

The complaint response report says how quickly a month answered and the complaints list shows what
is open. Neither names the complaint nobody replied to: one four months old with no answer is the
one a commissioner asks for by date, and a count of unanswered complaints does not say which.

A complaint counts as unanswered when it has no response date on or before the day the report is
run, and the wait runs from the day it was received.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint


@dataclass(frozen=True, slots=True)
class UnansweredComplaint:
    """One complaint nobody has answered."""

    reference: str
    received_on: date
    raised_by: str
    acknowledged: bool
    waiting_days: int


@dataclass(frozen=True, slots=True)
class ComplaintUnanswered:
    """Every unanswered complaint, the longest wait first."""

    as_of: date
    rows: tuple[UnansweredComplaint, ...]

    @property
    def complaints(self) -> int:
        return len(self.rows)

    @property
    def unacknowledged(self) -> int:
        return sum(1 for row in self.rows if not row.acknowledged)

    @property
    def longest_wait(self) -> int:
        return max((row.waiting_days for row in self.rows), default=0)


def complaint_unanswered(
    database: Database, *, as_of: date, lookback_days: int = 1095
) -> ComplaintUnanswered:
    """Which complaints have no answer as of a day."""
    records: Sequence[Complaint] = complaint_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    rows: list[UnansweredComplaint] = []
    for complaint in records:
        if complaint.responded_on is not None or complaint.closed_on is not None:
            continue
        rows.append(
            UnansweredComplaint(
                reference=complaint.reference,
                received_on=complaint.received_on,
                raised_by=complaint.raised_by,
                acknowledged=complaint.acknowledged_on is not None,
                waiting_days=(as_of - complaint.received_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.waiting_days, row.reference))
    return ComplaintUnanswered(as_of=as_of, rows=tuple(rows))
