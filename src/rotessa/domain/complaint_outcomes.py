"""How the complaints a period took in ended, and how long each one took.

A complaints report lists what is still open and what is late, which is the list somebody
works through this week. A contract review asks the other question: of the complaints this
quarter took in, how many are closed, what were they about, and how long did the agency
take. The clock runs from the day the complaint arrived to the day it was closed, and a
complaint still open has no answer to give yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database

#: What a complaint with nothing written in its outcome column is called.
NO_OUTCOME = "no outcome recorded"


@dataclass(frozen=True, slots=True)
class OutcomeCount:
    """One outcome, and the complaints that ended with it."""

    outcome: str
    complaints: int
    days_to_close: int

    @property
    def average_days(self) -> int:
        if self.complaints == 0:
            return 0
        return self.days_to_close // self.complaints


@dataclass(frozen=True, slots=True)
class ComplaintSummary:
    """A window's complaints: how many arrived, how many closed, and how long it took."""

    received: int
    closed: int
    open: int
    days_to_close: int
    outcomes: tuple[OutcomeCount, ...]

    @property
    def average_days_to_close(self) -> int:
        """How long a closed complaint took, rounded down to whole days."""
        if self.closed == 0:
            return 0
        return self.days_to_close // self.closed

    @property
    def closed_bp(self) -> int:
        """The share of the window's complaints that are closed, in basis points."""
        if self.received == 0:
            return 0
        return (self.closed * 10_000) // self.received


def complaint_outcomes(database: Database, *, start: date, end: date) -> ComplaintSummary:
    """Every complaint received in the window, with what became of it.

    The window is the day the complaint arrived, so a complaint raised in March and closed
    in June belongs to March: a period's complaints are the ones it took in.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = complaint_store.between(database, start=start, end=end)
    totals: dict[str, list[int]] = {}
    closed = 0
    days_to_close = 0
    for complaint in rows:
        outcome = complaint.outcome.strip() or NO_OUTCOME
        entry = totals.setdefault(outcome, [0, 0])
        entry[0] += 1
        if complaint.state is ComplaintState.CLOSED and complaint.closed_on is not None:
            closed += 1
            days = (complaint.closed_on - complaint.received_on).days
            days_to_close += days
            entry[1] += days
    return ComplaintSummary(
        received=len(rows),
        closed=closed,
        open=len(rows) - closed,
        days_to_close=days_to_close,
        outcomes=tuple(
            OutcomeCount(outcome=outcome, complaints=counts[0], days_to_close=counts[1])
            for outcome, counts in sorted(totals.items(), key=lambda item: (-item[1][0], item[0]))
        ),
    )
