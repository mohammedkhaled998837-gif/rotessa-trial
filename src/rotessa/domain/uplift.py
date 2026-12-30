"""Putting the uplift a contract agreed onto the rate it pays.

A contract's terms carry an uplift, and the rate schedule carries what an hour is
worth. Applying one to the other is a small calculation with a large consequence: it
reprices every hour the funder buys from the day it starts, so it is planned first and
written second, and the plan is what the operator reads before anything moves.

The new rate is the old one raised by the agreed basis points, rounded half up to the
penny. The rounding is stated once, here, because a contract repriced by a different
rule each time is a contract nobody can audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import Clock
from rotessa.domain import parties, rates
from rotessa.errors import InputError
from rotessa.store import rates as rate_store
from rotessa.store import terms as term_store
from rotessa.store.database import Database
from rotessa.store.records import FunderRate


def uplifted_cents(rate_cents: int, uplift_bp: int) -> int:
    """A rate raised by basis points, rounded half up to the penny."""
    return (rate_cents * (10_000 + uplift_bp) + 5_000) // 10_000


@dataclass(frozen=True, slots=True)
class UpliftStep:
    """What one contract's rate becomes if its uplift is applied."""

    funder_reference: str
    funder_name: str
    from_day: date
    uplift_bp: int
    old_cents: int
    new_cents: int

    @property
    def change_cents(self) -> int:
        return self.new_cents - self.old_cents


def plan_uplift(database: Database, *, funder_reference: str, from_day: date) -> UpliftStep:
    """The rate a contract's agreed uplift would produce, without writing it.

    The terms in force on the day set the uplift, and the rate in force on the day is
    what it is applied to, so a plan reads the contract exactly as it stands that
    morning rather than as it was first agreed.
    """
    funder = parties.require_funder(database, funder_reference)
    terms = term_store.terms_on(database, funder.id, from_day)
    if terms is None:
        raise InputError(
            "this funder has no terms agreed for that day",
            context={"funder": funder.reference, "day": from_day.isoformat()},
        )
    if terms.uplift_bp == 0:
        raise InputError(
            "the terms in force carry no uplift",
            context={"funder": funder.reference, "from": terms.effective_from.isoformat()},
        )
    old_cents = rate_store.rate_on(
        database,
        rate_store.FUNDER_SCHEDULE,
        funder.id,
        from_day,
        fallback_cents=funder.hourly_rate_cents,
    )
    return UpliftStep(
        funder_reference=funder.reference,
        funder_name=funder.name,
        from_day=from_day,
        uplift_bp=terms.uplift_bp,
        old_cents=old_cents,
        new_cents=uplifted_cents(old_cents, terms.uplift_bp),
    )


def apply_uplift(
    database: Database,
    clock: Clock,
    *,
    funder_reference: str,
    from_day: date,
    actor: str,
) -> tuple[UpliftStep, FunderRate]:
    """Plan a contract's uplift and write the rate it produces.

    The plan is returned with the row so the caller can report what moved, and the
    write goes through the same schedule a hand-entered rate does, which is what keeps
    the audit trail and the duplicate-day refusal in one place.
    """
    step = plan_uplift(database, funder_reference=funder_reference, from_day=from_day)
    funder = parties.require_funder(database, funder_reference)
    rate = rates.schedule_funder_rate(
        database,
        clock,
        funder=funder,
        effective_from=from_day,
        hourly_rate_cents=step.new_cents,
        actor=actor,
        note=f"{step.uplift_bp / 100:.2f}% uplift",
    )
    return step, rate
