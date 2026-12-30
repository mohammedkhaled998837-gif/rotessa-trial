"""How much a funder may owe before a new invoice is refused.

The rule is here rather than inside the invoice builder because it is a decision
about a funder, and because the invoice builder is already the longest function in
the domain. It reads the same ageing rows the collection reports read, so the
refusal and the report cannot disagree about what is late.
"""

from __future__ import annotations

from datetime import date

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.errors import InputError, RuleError
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Funder


def overdue_for(database: Database, *, funder_reference: str, as_of: date) -> int:
    """What one funder owes past its due dates on a given day."""
    return sum(
        row.due_cents
        for row in billing_store.ageing(database, as_of=as_of)
        if row.funder_reference == funder_reference
    )


def refuse_when_at_limit(database: Database, funder: Funder, *, as_of: date) -> None:
    """Refuse a new invoice when the funder is already at its agreed arrears.

    Zero is no limit: an agency that has not agreed one should not be refused
    work out of nowhere.
    """
    if not funder.arrears_limit_cents:
        return
    overdue = overdue_for(database, funder_reference=funder.reference, as_of=as_of)
    if overdue < funder.arrears_limit_cents:
        return
    raise RuleError(
        f"{funder.reference} is at its arrears limit: {overdue} cents is past its due dates",
        hint=(
            "raise the limit with `funder limit` or collect what is owed "
            "before invoicing another period"
        ),
        context={
            "funder": funder.reference,
            "overdue_cents": overdue,
            "limit_cents": funder.arrears_limit_cents,
        },
    )


def set_retention(
    database: Database, clock: Clock, *, funder_reference: str, retained_bp: int, actor: str
) -> Funder:
    """Agree the share of each invoice this funder keeps back until the period ends."""
    if not 0 <= retained_bp <= 10_000:
        raise InputError(
            "a retention has to be between 0 and 100 percent",
            hint="pass 0 to retain nothing",
            context={"field": "percent", "value": str(retained_bp)},
        )
    funder = party_store.find_funder(database, funder_reference)
    if funder is None:
        raise InputError("no funder with that reference", context={"reference": funder_reference})
    with database.transaction():
        party_store.update_funder(database, funder.id, {"retained_bp": retained_bp})
        journal(
            database,
            clock,
            actor,
            action="funder.retention",
            entity="funder",
            entity_id=funder.id,
            detail={"funder": funder.reference, "retained_bp": retained_bp},
        )
    return party_store.get_funder(database, funder.id)


def set_arrears_limit(
    database: Database, clock: Clock, *, funder_reference: str, limit_cents: int, actor: str
) -> Funder:
    """Agree how much this funder may owe before a new invoice is refused."""
    if limit_cents < 0:
        raise InputError(
            "an arrears limit cannot be negative",
            hint="pass 0 to remove the limit",
            context={"field": "amount", "value": str(limit_cents)},
        )
    funder = party_store.find_funder(database, funder_reference)
    if funder is None:
        raise InputError("no funder with that reference", context={"reference": funder_reference})
    with database.transaction():
        party_store.update_funder(database, funder.id, {"arrears_limit_cents": limit_cents})
        journal(
            database,
            clock,
            actor,
            action="funder.arrears_limit",
            entity="funder",
            entity_id=funder.id,
            detail={"funder": funder.reference, "limit_cents": limit_cents},
        )
    return party_store.get_funder(database, funder.id)
