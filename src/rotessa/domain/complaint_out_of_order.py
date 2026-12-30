"""The complaints whose own dates run backwards.

A complaint is received, acknowledged, answered and closed, in that order. A record whose answer
comes before its acknowledgement, or whose closure comes before its answer, is a set of dates keyed
in the wrong boxes. The response-time report then reads a negative number, the acknowledgement it
counts was never sent, and the complaint looks handled twice as fast as it was.

A complaint counts when it was received in the window and any two of its own dates are out of order.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import complaints as complaint_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ComplaintOutOfOrder:
    """One complaint whose dates do not run forwards."""

    reference: str
    received_on: date
    acknowledged_on: date | None
    responded_on: date | None
    closed_on: date | None

    @property
    def what_is_wrong(self) -> str:
        """The first step that runs backwards, in words."""
        if self.acknowledged_on is not None and self.acknowledged_on < self.received_on:
            return "acknowledged before it was received"
        if (
            self.acknowledged_on is not None
            and self.responded_on is not None
            and self.responded_on < self.acknowledged_on
        ):
            return "answered before it was acknowledged"
        return "closed before it was answered"


@dataclass(frozen=True, slots=True)
class ComplaintOutOfOrderReport:
    """Every such complaint, the earliest first."""

    rows: tuple[ComplaintOutOfOrder, ...]
    received: int

    @property
    def complaints(self) -> int:
        return len(self.rows)


def complaint_out_of_order(
    database: Database, *, start: date, end: date
) -> ComplaintOutOfOrderReport:
    """Which complaints in the window have dates that run backwards."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        ComplaintOutOfOrder(
            reference=str(row["reference"]),
            received_on=coerce.day(str(row["received_on"]), column="complaints.received_on"),
            acknowledged_on=_maybe_day(row["acknowledged_on"]),
            responded_on=_maybe_day(row["responded_on"]),
            closed_on=_maybe_day(row["closed_on"]),
        )
        for row in complaint_store.out_of_order(database, start=start, end=end)
    ]
    received = len(complaint_store.between(database, start=start, end=end))
    return ComplaintOutOfOrderReport(rows=tuple(rows), received=received)


def _maybe_day(value: object) -> date | None:
    if value is None:
        return None
    return coerce.day(str(value), column="complaints.date")
