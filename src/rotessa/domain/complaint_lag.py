"""How long a complaint takes to answer, and to close.

The complaints report says which are open and what is late, and the outcomes report says how a
period's complaints ended. Neither says how long the ones that did finish took, which is the
figure a funder asks for and the one the agency can move.

Each step is counted from the day the complaint was received, because that is the clock the
complainant is watching. A step that has not happened is unknown rather than zero: an open
complaint has no closing time, and pretending it closed on the day it arrived would flatter the
median.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import median

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintLag:
    """One complaint's days at each step, counted from the day it was received."""

    reference: str
    received_on: date
    outcome: str
    state: str
    acknowledged_days: int | None
    responded_days: int | None
    closed_days: int | None


@dataclass(frozen=True, slots=True)
class ComplaintLagReport:
    """Every complaint received in the window, the slowest to close first."""

    rows: tuple[ComplaintLag, ...]

    @property
    def acknowledged_median_days(self) -> int | None:
        return _median([row.acknowledged_days for row in self.rows])

    @property
    def responded_median_days(self) -> int | None:
        return _median([row.responded_days for row in self.rows])

    @property
    def closed_median_days(self) -> int | None:
        return _median([row.closed_days for row in self.rows])

    @property
    def closed(self) -> tuple[ComplaintLag, ...]:
        """The complaints that have finished."""
        return tuple(row for row in self.rows if row.closed_days is not None)


def complaint_lag(database: Database, *, start: date, end: date) -> ComplaintLagReport:
    """How long each complaint received in the window took to answer and to close."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        ComplaintLag(
            reference=complaint.reference,
            received_on=complaint.received_on,
            outcome=complaint.outcome,
            state=str(complaint.state),
            acknowledged_days=_days_between(complaint.received_on, complaint.acknowledged_on),
            responded_days=_days_between(complaint.received_on, complaint.responded_on),
            closed_days=_days_between(complaint.received_on, complaint.closed_on),
        )
        for complaint in complaint_store.between(database, start=start, end=end)
    ]
    return ComplaintLagReport(
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.closed_days is None,
                    -(row.closed_days or 0),
                    row.reference,
                ),
            )
        )
    )


def _days_between(start: date, end: date | None) -> int | None:
    """Whole days from one step to the next, or None when the step has not happened."""
    if end is None:
        return None
    return (end - start).days


def _median(days: list[int | None]) -> int | None:
    """The middle of the steps that happened, or None when none did."""
    counted = [day for day in days if day is not None]
    if not counted:
        return None
    return round(median(counted))
