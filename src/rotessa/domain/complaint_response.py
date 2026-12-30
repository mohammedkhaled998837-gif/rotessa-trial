"""How quickly complaints were acknowledged and answered, month by month.

shows the pace: a month that took nine days to acknowledge a complaint is what a commissioner asks
shows the pace: a month that took nine days to acknowledge a complaint is the thing a commissioner
asks about, and a pace that drifts out over three months is invisible in a list of open items.

Every figure is counted off the complaint's own dates, so a complaint with no answer yet counts as
received and not as answered, and a month's mean is over the complaints that reached that step.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint


@dataclass(frozen=True, slots=True)
class ComplaintMonth:
    """One month of complaints and how far each got."""

    month_start: date
    received: int
    acknowledged: int
    responded: int
    closed: int
    acknowledge_days: int
    respond_days: int
    close_days: int

    @property
    def mean_acknowledge_days(self) -> float | None:
        return None if self.acknowledged == 0 else self.acknowledge_days / self.acknowledged

    @property
    def mean_respond_days(self) -> float | None:
        return None if self.responded == 0 else self.respond_days / self.responded

    @property
    def mean_close_days(self) -> float | None:
        return None if self.closed == 0 else self.close_days / self.closed


@dataclass(frozen=True, slots=True)
class ComplaintResponse:
    """The months of the window and the complaints still unanswered at its end."""

    months: tuple[ComplaintMonth, ...]
    unanswered: int

    @property
    def received(self) -> int:
        return sum(month.received for month in self.months)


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


def complaint_response(
    database: Database, *, start: date, end: date, today: date | None = None
) -> ComplaintResponse:
    """How quickly each month's complaints were acknowledged, answered and closed."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    as_of = end if today is None else today
    complaints: Sequence[Complaint] = complaint_store.between(database, start=start, end=end)

    months: list[ComplaintMonth] = []
    for month in _span(start, end):
        in_month = [c for c in complaints if _month_start(c.received_on) == month]
        tally = {"acknowledged": 0, "responded": 0, "closed": 0}
        days = {"acknowledged": 0, "responded": 0, "closed": 0}
        for complaint in in_month:
            for step, reached in (
                ("acknowledged", complaint.acknowledged_on),
                ("responded", complaint.responded_on),
                ("closed", complaint.closed_on),
            ):
                if reached is not None:
                    tally[step] += 1
                    days[step] += (reached - complaint.received_on).days
        months.append(
            ComplaintMonth(
                month_start=month,
                received=len(in_month),
                acknowledged=tally["acknowledged"],
                responded=tally["responded"],
                closed=tally["closed"],
                acknowledge_days=days["acknowledged"],
                respond_days=days["responded"],
                close_days=days["closed"],
            )
        )

    unanswered = sum(
        1
        for c in complaints
        if c.responded_on is None and c.closed_on is None and c.received_on <= as_of
    )
    return ComplaintResponse(months=tuple(months), unanswered=unanswered)
