"""How long each rate has stood, and the money that runs through it.

A rate schedule is dated: a change starts on a day and leaves every day before it alone. That
makes the day of the last change a fact worth asking about, and it is the one nobody looks at.
A contract that has paid the same hour for two years is a contract nobody has been back to, and
a carer on the same pay for as long is a conversation nobody has had.

The money is what the rate carried in the window: the billing issued against a contract, and
the pay of the care a carer delivered. Read against the age of the rate it says which of the
two is worth opening first, because a stale rate on a small contract is a small problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import billing as billing_store
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: Which side of the agency a read is about.
SIDES = ("funder", "carer")

#: Both lists are read whole: a rate with no recent money on it is exactly what this report
#: is for, so a truncated list would hide the answer.
FUNDER_LIMIT = 1000
CARER_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class StaleRate:
    """One contract's or one carer's rate, how long it has stood and what it carried."""

    reference: str
    name: str
    rate_cents: int
    #: The day the rate last changed, or None when it has never been changed.
    last_changed_on: date | None
    money_in_window_cents: int

    def days_since_change(self, *, as_of: date) -> int | None:
        """How long the rate has stood at the end of the window, or None if unknown."""
        if self.last_changed_on is None:
            return None
        return (as_of - self.last_changed_on).days


@dataclass(frozen=True, slots=True)
class RateAgeing:
    """Every rate on one side of the agency, the one that has stood longest first."""

    side: str
    as_of: date
    rows: tuple[StaleRate, ...]

    @property
    def money_in_window_cents(self) -> int:
        return sum(row.money_in_window_cents for row in self.rows)

    @property
    def oldest_days(self) -> int | None:
        """The longest a rate has stood, or None when no rate has a change date."""
        ages = [
            days
            for row in self.rows
            if (days := row.days_since_change(as_of=self.as_of)) is not None
        ]
        return max(ages) if ages else None


def rate_ageing(database: Database, *, start: date, end: date, side: str = "funder") -> RateAgeing:
    """How long each rate has stood, on the side the caller asked for."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    if side == "carer":
        return carer_rate_ageing(database, start=start, end=end)
    if side != "funder":
        raise InputError(
            "that is not a side of the agency",
            hint=f"ask for one of: {', '.join(SIDES)}",
            context={"field": "side", "value": side},
        )
    return funder_rate_ageing(database, start=start, end=end)


def funder_rate_ageing(database: Database, *, start: date, end: date) -> RateAgeing:
    """What each contract pays an hour, how long that rate has stood and what it billed."""
    billed = dict(billing_store.billed_by_funder(database, start=start, end=end))
    changed = rate_store.last_change_by(database, rate_store.FUNDER_SCHEDULE)
    rows = [
        StaleRate(
            reference=funder.reference,
            name=funder.name,
            rate_cents=rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                end,
                fallback_cents=funder.hourly_rate_cents,
            ),
            last_changed_on=changed.get(funder.id),
            money_in_window_cents=billed.get(funder.reference, 0),
        )
        for funder in party_store.list_funders(database)
    ]
    return RateAgeing(side="funder", as_of=end, rows=_stalest_first(rows, as_of=end))


def carer_rate_ageing(database: Database, *, start: date, end: date) -> RateAgeing:
    """What each carer earns an hour, how long that rate has stood and the pay it carried."""
    minutes: dict[str, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        if visit.carer_id is None:
            continue
        minutes[visit.carer_id] = minutes.get(visit.carer_id, 0) + (visit.minutes_delivered or 0)
    changed = rate_store.last_change_by(database, rate_store.CARER_SCHEDULE)
    rows: list[StaleRate] = []
    for carer in carer_store.list_carers(database):
        rate = rate_store.rate_on(
            database,
            rate_store.CARER_SCHEDULE,
            carer.id,
            end,
            fallback_cents=carer.pay_rate_cents,
        )
        delivered = minutes.get(carer.id, 0)
        rows.append(
            StaleRate(
                reference=carer.reference,
                name=carer.name,
                rate_cents=rate,
                last_changed_on=changed.get(carer.id),
                money_in_window_cents=round(delivered * rate / 60),
            )
        )
    return RateAgeing(side="carer", as_of=end, rows=_stalest_first(rows, as_of=end))


def _stalest_first(rows: list[StaleRate], *, as_of: date) -> tuple[StaleRate, ...]:
    """The rate that has stood longest first, and the ones with no change date after them."""

    def key(row: StaleRate) -> tuple[bool, int, str]:
        days = row.days_since_change(as_of=as_of)
        return (days is None, -(days or 0), row.reference)

    return tuple(sorted(rows, key=key))
