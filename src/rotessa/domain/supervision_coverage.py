"""
How much of the team had a supervision conversation, month by month. The supervision report
says which carers are missing a conversation or have one falling due, and the supervision
trend counts the conversations a month. Neither says how much of the team that is: forty
conversations across forty carers is a covered team, and forty across eighty is half of one.
The carers are the ones on the books at the end of the month, counted from the day each was
taken on, because a carer who joined in March was not covered in January and should not be
counted there.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo

from rotessa.clock import UTC, day_of
from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database

#: Every carer is read: the denominator is the team, not the ones who had a conversation.
CARER_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class CoverageMonth:
    """One month's supervision conversations against the team on the books."""

    month_start: date
    conversations: int
    carers_supervised: int
    carers_on_books: int

    @property
    def covered_bp(self) -> int:
        """The share of the team that had a conversation, in basis points."""
        if self.carers_on_books <= 0:
            return 0
        return round(self.carers_supervised * 10_000 / self.carers_on_books)


@dataclass(frozen=True, slots=True)
class SupervisionCoverage:
    """Every month with a conversation in it, earliest first."""

    rows: tuple[CoverageMonth, ...]

    @property
    def conversations(self) -> int:
        return sum(row.conversations for row in self.rows)


def supervision_coverage(
    database: Database, *, start: date, end: date, zone: tzinfo = UTC
) -> SupervisionCoverage:
    """How much of the team was supervised in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    joined = {
        carer.id: day_of(carer.created_at, zone=zone) for carer in carer_store.list_carers(database)
    }
    counted: dict[date, list[set[str]]] = {}
    for supervision in supervision_store.between(database, start=start, end=end):
        month = supervision.held_on.replace(day=1)
        running = counted.setdefault(month, [set(), set()])
        running[0].add(supervision.carer_id)
    rows: list[CoverageMonth] = []
    for month, (carers, _) in counted.items():
        month_end = _month_end(month)
        on_books = sum(1 for day in joined.values() if day <= month_end)
        rows.append(
            CoverageMonth(
                month_start=month,
                conversations=sum(
                    1
                    for supervision in supervision_store.between(
                        database, start=month, end=month_end
                    )
                ),
                carers_supervised=len(carers),
                carers_on_books=on_books,
            )
        )
    return SupervisionCoverage(rows=tuple(sorted(rows, key=lambda row: row.month_start)))


def _month_end(month: date) -> date:
    """The last day of the month a month start belongs to."""
    if month.month == 12:
        following = date(month.year + 1, 1, 1)
    else:
        following = date(month.year, month.month + 1, 1)
    return following.fromordinal(following.toordinal() - 1)
