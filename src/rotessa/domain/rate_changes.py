"""The rate changes made in a window, and what each one moved.

The rate ageing report says how long each rate has stood and the rate trend says what an hour was
worth month by month. Neither says what was agreed: a rate that moved three times in a year and a
rate that moved once can end at the same figure, and the negotiation behind them is a different
story.

Each change is read against the rate in force the day before it, because that is what it replaced.
A first rate on a new contract has nothing behind it and is shown without a change rather than as a
rise from zero.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database

#: Which side of the agency a read is about.
SIDES = ("funder", "carer")

#: What the schedule answers when no earlier rate was ever set: a rate is never negative.
NO_EARLIER_RATE = -1


@dataclass(frozen=True, slots=True)
class RateChange:
    """One rate that started on a day, and the rate it replaced."""

    reference: str
    name: str
    effective_from: date
    rate_cents: int
    previous_cents: int | None

    @property
    def change_cents(self) -> int | None:
        """What the rate moved, or None when there was nothing behind it."""
        if self.previous_cents is None:
            return None
        return self.rate_cents - self.previous_cents

    @property
    def change_bp(self) -> int | None:
        """The move as a share of the old rate, in basis points."""
        change = self.change_cents
        if change is None or not self.previous_cents:
            return None
        return round(change * 10_000 / self.previous_cents)


@dataclass(frozen=True, slots=True)
class RateChanges:
    """Every rate that started in the window, earliest first."""

    side: str
    rows: tuple[RateChange, ...]

    @property
    def rises(self) -> tuple[RateChange, ...]:
        """The changes that put a rate up."""
        return tuple(row for row in self.rows if (row.change_cents or 0) > 0)

    @property
    def cuts(self) -> tuple[RateChange, ...]:
        """The changes that put a rate down."""
        return tuple(row for row in self.rows if (row.change_cents or 0) < 0)

    @property
    def median_change_bp(self) -> int | None:
        """The middle move of the changes that had something behind them."""
        moves = sorted(row.change_bp for row in self.rows if row.change_bp is not None)
        if not moves:
            return None
        return moves[len(moves) // 2]


def rate_changes(
    database: Database, *, start: date, end: date, side: str = "funder"
) -> RateChanges:
    """The rate changes made in the window, on the side the caller asked for."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    if side == "funder":
        return _changes(
            database,
            start=start,
            end=end,
            side=side,
            schedule=rate_store.FUNDER_SCHEDULE,
            owner=lambda owner_id: _funder(database, owner_id),
        )
    if side == "carer":
        return _changes(
            database,
            start=start,
            end=end,
            side=side,
            schedule=rate_store.CARER_SCHEDULE,
            owner=lambda owner_id: _carer(database, owner_id),
        )
    raise InputError(
        "that is not a side of the agency",
        hint=f"ask for one of: {', '.join(SIDES)}",
        context={"field": "side", "value": side},
    )


def _changes(
    database: Database,
    *,
    start: date,
    end: date,
    side: str,
    schedule: rate_store.Schedule,
    owner: Callable[[str], tuple[str, str]],
) -> RateChanges:
    """The changes on one schedule, with each read against the day before it."""
    rows: list[RateChange] = []
    for owner_id, effective_from, rate in rate_store.changes_between(
        database, schedule, start=start, end=end
    ):
        reference, name = owner(owner_id)
        previous = rate_store.rate_on(
            database,
            schedule,
            owner_id,
            effective_from - timedelta(days=1),
            fallback_cents=NO_EARLIER_RATE,
        )
        rows.append(
            RateChange(
                reference=reference,
                name=name,
                effective_from=effective_from,
                rate_cents=rate,
                previous_cents=None if previous == NO_EARLIER_RATE else previous,
            )
        )
    return RateChanges(
        side=side,
        rows=tuple(sorted(rows, key=lambda row: (row.effective_from, row.reference))),
    )


def _funder(database: Database, funder_id: str) -> tuple[str, str]:
    funder = party_store.get_funder(database, funder_id)
    return (funder.reference, funder.name)


def _carer(database: Database, carer_id: str) -> tuple[str, str]:
    carer = carer_store.get(database, carer_id)
    return (carer.reference, carer.name)
