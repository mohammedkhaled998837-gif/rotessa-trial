"""Registering funders and clients.

A funder is who pays and on what terms; a client is who receives care. Both are
registered once and referred to afterwards by their reference, so a rota line or
an invoice keeps pointing at the same party after a rename.
"""

from __future__ import annotations

from typing import TypeVar

from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id
from rotessa.specs.enums import ClientStatus, FunderStatus
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Client, Funder
from rotessa.store.settings import (
    SEQUENCE_CLIENT,
    SEQUENCE_FUNDER,
    format_client_reference,
    format_funder_reference,
    take_number,
)

MAX_HOURLY_RATE_CENTS = 10**9
MAX_TERMS_DAYS = 365


_PartyT = TypeVar("_PartyT", Carer, Funder, Client)


def _require(found: _PartyT | None, reference: str, *, noun: str) -> _PartyT:
    """The party with this reference, or a refusal that says what to run."""
    if found is None:
        raise InputError(
            f"no {noun} with that reference",
            hint=f"run: rotessa {noun} list",
            context={"reference": reference},
        )
    return found


def require_carer(database: Database, reference: str) -> Carer:
    """The carer with this reference, or a refusal that says what to run."""
    return _require(carer_store.find(database, reference), reference, noun="carer")


def require_funder(database: Database, reference: str) -> Funder:
    """The funder with this reference, or its name, or a refusal that says what to run."""
    found = party_store.find_funder_any(database, reference)
    if found is not None:
        return found
    return _by_name(party_store.find_funder_by_name(database, reference), reference, noun="funder")


def _by_name(found: list[_PartyT], reference: str, *, noun: str) -> _PartyT:
    """The one party with this name, refusing a name that matches more than one.

    The desk types what it knows: sometimes the code, sometimes the name off the plan. A name
    that matches two people is refused with the codes to choose between, because guessing which
    one somebody meant is how a note lands on the wrong client's record.
    """
    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        codes = ", ".join(party.reference for party in found)
        raise InputError(
            f"more than one {noun} has that name",
            hint=f"use the reference: {codes}",
            context={"name": reference, "matches": codes},
        )
    raise InputError(
        f"no {noun} with that reference or name",
        hint=f"run: rotessa {noun} list",
        context={"reference": reference},
    )


def require_client(database: Database, reference: str) -> Client:
    """The client with this reference, or its name, or a refusal that says what to run."""
    found = party_store.find_client_any(database, reference)
    if found is not None:
        return found
    return _by_name(party_store.find_client_by_name(database, reference), reference, noun="client")


def create_funder(
    database: Database,
    clock: Clock,
    *,
    name: str,
    hourly_rate_cents: int,
    actor: str,
    funded_minutes_per_week: int | None = None,
    payment_terms_days: int = 30,
) -> Funder:
    """Register the organisation that pays for care."""
    cleaned = name.strip()
    if not cleaned:
        raise InputError("a funder needs a name", context={"field": "name"})
    if hourly_rate_cents <= 0 or hourly_rate_cents > MAX_HOURLY_RATE_CENTS:
        raise InputError(
            "the hourly rate must be positive and within range",
            context={"field": "rate", "value": str(hourly_rate_cents)},
        )
    if funded_minutes_per_week is not None and funded_minutes_per_week < 0:
        raise InputError(
            "funded minutes cannot be negative",
            context={"field": "funded_minutes"},
        )
    if not 0 <= payment_terms_days <= MAX_TERMS_DAYS:
        raise InputError(
            f"payment terms must be between 0 and {MAX_TERMS_DAYS} days",
            context={"field": "terms"},
        )
    with database.transaction():
        now = clock.now()
        number = take_number(database, SEQUENCE_FUNDER)
        funder = Funder(
            id=new_id("fun", instant=now),
            reference=format_funder_reference(number),
            name=cleaned,
            hourly_rate_cents=hourly_rate_cents,
            funded_minutes_per_week=funded_minutes_per_week,
            payment_terms_days=payment_terms_days,
            status=FunderStatus.ACTIVE,
            arrears_limit_cents=0,
            retained_bp=0,
            created_at=now,
            updated_at=now,
        )
        party_store.insert_funder(database, funder)
        journal(
            database,
            clock,
            actor,
            action="funder.create",
            entity="funder",
            entity_id=funder.id,
            detail={
                "reference": funder.reference,
                "rate_cents": hourly_rate_cents,
                "funded_minutes": funded_minutes_per_week,
            },
        )
        return funder


def create_client(
    database: Database,
    clock: Clock,
    *,
    name: str,
    funder_reference: str,
    actor: str,
    address_line1: str | None = None,
    city: str | None = None,
    postcode: str | None = None,
    telephone: str | None = None,
    risk_flags: str = "",
) -> Client:
    """Register the person receiving care under a funder."""
    cleaned = name.strip()
    if not cleaned:
        raise InputError("a client needs a name", context={"field": "name"})
    funder = party_store.find_funder(database, funder_reference)
    if funder is None:
        raise InputError(
            "no funder with that reference",
            hint="register the funder first: rotessa funder add",
            context={"reference": funder_reference},
        )
    if funder.status is not FunderStatus.ACTIVE:
        raise RuleError(
            "that funder contract is closed",
            context={"funder": funder.reference},
        )
    flags = ",".join(sorted(part.strip().lower() for part in risk_flags.split(",") if part.strip()))
    with database.transaction():
        now = clock.now()
        number = take_number(database, SEQUENCE_CLIENT)
        client = Client(
            id=new_id("cli", instant=now),
            reference=format_client_reference(number),
            name=cleaned,
            funder_id=funder.id,
            address_line1=address_line1,
            city=city,
            postcode=postcode,
            telephone=telephone,
            risk_flags=flags,
            access_notes="",
            pets="",
            status=ClientStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        )
        party_store.insert_client(database, client)
        journal(
            database,
            clock,
            actor,
            action="client.create",
            entity="client",
            entity_id=client.id,
            detail={"reference": client.reference, "funder": funder.reference},
        )
        return client
