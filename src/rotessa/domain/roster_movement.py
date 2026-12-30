"""Who is on the books, and what moved them, month by month.

An access report says who has a door note and a utilisation report says what the care
came to; neither says whether the agency is growing or shrinking. A roll-forward does:
who was on the books at the start of a month, who started, who ended, and who is on
them at the end. The closing figure of one month is the opening figure of the next, so
the numbers have to be counted from the care itself rather than from a status field
that only says where a client is today.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.store import plans as plan_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientMonth:
    """One month of the roster: who was on it, what moved, and who is left."""

    month_start: date
    opening: int
    started: int
    ended: int

    @property
    def closing(self) -> int:
        """Who is on the books at the end of the month, counted the one way."""
        return self.opening + self.started - self.ended


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def client_movement(database: Database, *, start: date, end: date) -> list[ClientMonth]:
    """Every month in the window, rolled forward from the care plans' own dates.

    A client is on the books on a day when their care started on or before it and has
    not ended before it. The opening figure is the day before the month starts, so a
    client whose care begins on the first is counted as a start rather than as somebody
    who was already there, and the two figures cannot count the same client twice.

    Months with nothing in them are kept: a month that disappears from a roll-forward
    is a month somebody has to explain, and the closing figure has to survive it.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    spans = plan_store.plan_spans(database)
    months: list[ClientMonth] = []
    first = start.replace(day=1)
    while first <= end:
        month_end = _next_month(first) - timedelta(days=1)
        before = first - timedelta(days=1)
        opening = sum(
            1
            for _, starts_on, ends_on in spans
            if starts_on <= before and (ends_on is None or ends_on >= before)
        )
        started = sum(1 for _, starts_on, _ in spans if first <= starts_on <= month_end)
        ended = sum(
            1 for _, _, ends_on in spans if ends_on is not None and first <= ends_on <= month_end
        )
        months.append(ClientMonth(month_start=first, opening=opening, started=started, ended=ended))
        first = _next_month(first)
    return months
