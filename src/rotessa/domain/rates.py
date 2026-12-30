"""Scheduling a rate change, for either side of the agency.

A rate is dated. Adding one says what an hour is worth from a given day, and
leaves every day before it exactly as it was, so an issued invoice is never
repriced by a later contract and a paid run is never repriced by a later rise.

The funder schedule and the carer schedule differ only in what they are called
and which record they produce, so they share one implementation here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import TypeVar

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.errors import InputError
from rotessa.ids import new_id
from rotessa.store import coerce
from rotessa.store import rates as rate_store
from rotessa.store.database import Database
from rotessa.store.records import CarerRate, Funder, FunderRate

_RateT = TypeVar("_RateT", FunderRate, CarerRate)

MAX_RATE_CENTS = 10**9


@dataclass(frozen=True, slots=True)
class Audit:
    """What the journal entry for a rate change says it was."""

    action: str
    entity: str
    reference: str


def record_rate(
    database: Database,
    clock: Clock,
    schedule: rate_store.Schedule,
    owner_id: str,
    *,
    audit: Audit,
    effective_from: date,
    rate_cents: int,
    actor: str,
    note: str,
    make_row: Callable[[str, date, int, str], _RateT],
) -> _RateT:
    """Put one rate into a schedule, starting on a given day.

    Nothing already invoiced or paid changes: the new rate applies to work
    delivered from its first day onward.
    """
    if rate_cents <= 0 or rate_cents > MAX_RATE_CENTS:
        raise InputError(
            "the rate must be positive and within range",
            context={"field": "rate", "value": str(rate_cents)},
        )
    rate_store.refuse_duplicate(database, schedule, owner_id, effective_from)
    rate = make_row(new_id("rt", instant=clock.now()), effective_from, rate_cents, note.strip())
    with database.transaction():
        rate_store.insert(
            database,
            schedule,
            (
                rate.id,
                owner_id,
                coerce.store_day(effective_from),
                rate_cents,
                rate.note,
                coerce.store_instant(rate.created_at),
                actor,
            ),
        )
        journal(
            database,
            clock,
            actor,
            action=audit.action,
            entity=audit.entity,
            entity_id=owner_id,
            detail={
                "reference": audit.reference,
                "effective_from": effective_from.isoformat(),
                "rate_cents": rate_cents,
            },
        )
    return rate


def schedule_funder_rate(
    database: Database,
    clock: Clock,
    *,
    funder: Funder,
    effective_from: date,
    hourly_rate_cents: int,
    actor: str,
    note: str = "",
) -> FunderRate:
    """Schedule a change to what a funder pays."""
    return record_rate(
        database,
        clock,
        rate_store.FUNDER_SCHEDULE,
        funder.id,
        audit=Audit("funder.rate", "funder", funder.reference),
        effective_from=effective_from,
        rate_cents=hourly_rate_cents,
        actor=actor,
        note=note,
        make_row=lambda rate_id, day_on, cents, text: FunderRate(
            id=rate_id,
            funder_id=funder.id,
            effective_from=day_on,
            hourly_rate_cents=cents,
            note=text,
            created_at=clock.now(),
            created_by=actor,
        ),
    )
