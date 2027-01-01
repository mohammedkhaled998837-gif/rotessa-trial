"""How many supervision conversations happened a month, and who held them.

The supervision report lists the carers whose conversation is missing, late or falling due,
which is the list a manager works through. A review asks whether the agency is keeping up:
how many conversations a month, how many carers they covered, and whether the number is
falling while the team grows.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, month_starts
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionMonth:
    """One month's supervision conversations and the carers they covered."""

    month_start: date
    conversations: int
    carers: int


def supervision_trend(database: Database, *, start: date, end: date) -> list[SupervisionMonth]:
    """Every month in the window, earliest first, with the quiet months kept.

    A month with no conversation is the month a review asks about, so it keeps its row:
    a trend that drops the empty months cannot show a gap at all.
    """
    check_window(start, end)
    held: dict[date, set[str]] = {}
    for first in month_starts(start, end):
        held[first] = set()
    counts: dict[date, int] = dict.fromkeys(held, 0)
    for supervision in supervision_store.between(database, start=start, end=end):
        month = supervision.held_on.replace(day=1)
        if month not in held:
            continue
        counts[month] += 1
        held[month].add(supervision.carer_id)
    return [
        SupervisionMonth(month_start=month, conversations=counts[month], carers=len(held[month]))
        for month in sorted(held)
    ]
