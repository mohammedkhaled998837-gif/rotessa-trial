"""How long each carer went between supervisions, month by month.

The supervision list shows who was seen and when, and the supervision due report shows who is next.
Neither shows the gap: a carer seen twice in one week and then not for four months reads as two
supervisions in a list, and the four months are the part a commissioner asks about.

A gap is measured between two supervisions of the same carer and is read against the month of the
later one, so a long silence shows up in the month it ended. A carer who has never been seen has no
gap to measure and is counted as overdue against the day their next one was due instead.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise

from rotessa.errors import InputError
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision


@dataclass(frozen=True, slots=True)
class SupervisionMonth:
    """One month of supervisions and the gaps they closed."""

    month_start: date
    supervisions: int
    carers: int
    gaps: int
    gap_days: int
    longest_gap: int

    @property
    def mean_gap(self) -> float | None:
        """How long the month's closed gaps were, on average, in days."""
        if self.gaps == 0:
            return None
        return self.gap_days / self.gaps


@dataclass(frozen=True, slots=True)
class SupervisionGap:
    """The months of the window and who is past their next supervision."""

    months: tuple[SupervisionMonth, ...]
    overdue: int
    longest_gap: int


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


def _gaps(records: Sequence[Supervision]) -> list[tuple[date, int]]:
    """Each carer's gaps as the later date of the pair and the days between."""
    by_carer: dict[str, list[date]] = {}
    for record in records:
        by_carer.setdefault(record.carer_id, []).append(record.held_on)
    gaps: list[tuple[date, int]] = []
    for dates in by_carer.values():
        ordered = sorted(dates)
        for earlier, later in pairwise(ordered):
            gaps.append((later, (later - earlier).days))
    return gaps


def supervision_gap(database: Database, *, start: date, end: date) -> SupervisionGap:
    """How long each carer went between supervisions in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    lookback = start - timedelta(days=366)
    records: Sequence[Supervision] = supervision_store.between(database, start=lookback, end=end)
    gaps = _gaps(records)

    months: list[SupervisionMonth] = []
    for month in _span(start, end):
        held = [record for record in records if _month_start(record.held_on) == month]
        in_month = [days for later, days in gaps if _month_start(later) == month]
        months.append(
            SupervisionMonth(
                month_start=month,
                supervisions=len(held),
                carers=len({record.carer_id for record in held}),
                gaps=len(in_month),
                gap_days=sum(in_month),
                longest_gap=max(in_month, default=0),
            )
        )

    latest: dict[str, date] = {}
    for record in records:
        if record.carer_id not in latest or record.next_due_on > latest[record.carer_id]:
            latest[record.carer_id] = record.next_due_on
    overdue = sum(1 for due in latest.values() if due < end)
    longest = max((days for _, days in gaps), default=0)
    return SupervisionGap(months=tuple(months), overdue=overdue, longest_gap=longest)
