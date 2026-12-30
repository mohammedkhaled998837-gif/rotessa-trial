"""Suspending, closing and re-opening a funder or a client.

Closing a client is the one that has to be careful: it is refused while visits
are still on the books, because a closed client with a visit tomorrow is a
client nobody is going to visit.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TypeVar

from rotessa.domain.base import Clock, RuleError, journal
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus, FunderStatus
from rotessa.store import billing_reports
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Client, Funder

_PartyT = TypeVar("_PartyT", Client, Funder)


def _set_status(
    database: Database,
    clock: Clock,
    actor: str,
    *,
    entity: str,
    row_id: str,
    reference: str,
    was: str,
    becomes: str,
    update: Callable[[Database, str, Mapping[str, object]], None],
    extra: Mapping[str, object] | None = None,
    reason: str = "",
    requires_reason: bool = False,
) -> None:
    """Write a party's new status and its audit entry in one transaction.

    A status change that ends or suspends somebody's care is the same kind of event as voiding an
    invoice or writing off a debt: somebody will ask why, months later, and the answer has to be on
    the record. The refusal lives here, in the one place both parties' status is written, so a new
    caller inherits it instead of remembering it.
    """
    cleaned = reason.strip()
    if requires_reason and not cleaned:
        raise InputError(
            f"that is the end of the {entity}'s care, so it needs a reason",
            hint="pass --reason with what happened",
            context={"entity": entity, "reference": reference},
        )
    with database.transaction():
        update(database, row_id, {"status": becomes, "updated_at": store_instant(clock.now())})
        journal(
            database,
            clock,
            actor,
            action=f"{entity}.status",
            entity=entity,
            entity_id=row_id,
            detail={
                "reference": reference,
                "from": was,
                "to": becomes,
                "reason": cleaned,
                **(extra or {}),
            },
        )


def set_access(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    access_notes: str,
    pets: str,
    actor: str,
) -> Client:
    """Record how a carer gets in and what is waiting inside.

    This is the note a carer reads on the doorstep, so it is written in the
    family's words and it replaces whatever was there: an out-of-date key safe
    code is worse than none, because the carer will try it.
    """
    client = party_store.get_client(database, client_id)
    cleaned_notes = access_notes.strip()
    cleaned_pets = pets.strip()
    with database.transaction():
        party_store.update_client(
            database,
            client.id,
            {
                "access_notes": cleaned_notes,
                "pets": cleaned_pets,
                "updated_at": store_instant(clock.now()),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="client.access",
            entity="client",
            entity_id=client.id,
            detail={
                "reference": client.reference,
                "notes_chars": str(len(cleaned_notes)),
                "pets": cleaned_pets,
            },
        )
    return party_store.get_client(database, client.id)


def set_client_status(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    status: ClientStatus,
    actor: str,
    release_visits: bool = False,
    reason: str = "",
) -> Client:
    """Suspend, reactivate or close a client's care.

    Closing a client is the end of their care, so it is refused while visits
    are still on the books: closing first and cancelling later is how a missed
    visit nobody noticed gets created. The caller can say the visits are already
    dealt with, and that decision is recorded.
    """
    client = party_store.get_client(database, client_id)
    if status is ClientStatus.CLOSED and not release_visits:
        open_visits = visit_store.open_between(database, client_id=client.id)
        if open_visits:
            raise RuleError(
                "that client still has visits to deliver or cancel",
                hint="cancel them first, or close with --release-visits",
                context={"client": client.reference, "open_visits": str(len(open_visits))},
            )
    _set_status(
        database,
        clock,
        actor,
        entity="client",
        row_id=client.id,
        reference=client.reference,
        was=str(client.status),
        becomes=str(status),
        update=party_store.update_client,
        extra={"released_visits": release_visits},
        reason=reason,
        requires_reason=status is not ClientStatus.ACTIVE,
    )
    return party_store.get_client(database, client.id)


def set_funder_status(
    database: Database,
    clock: Clock,
    *,
    funder_id: str,
    status: FunderStatus,
    actor: str,
    reason: str = "",
) -> Funder:
    """Open or close a funder's contract.

    Closing a contract is refused while it still has live clients, because a
    client with no funder is care nobody is paying for, and while a draft
    invoice is waiting, because a draft that outlives its contract is a bill
    that will never be issued. Invoicing a closed contract is still allowed:
    the final invoice for care already delivered is exactly what closing after
    the fact looks like.
    """
    funder = party_store.get_funder(database, funder_id)
    if status is FunderStatus.CLOSED and funder.status is not FunderStatus.CLOSED:
        live = party_store.count_clients(database, funder_id=funder.id, status=ClientStatus.ACTIVE)
        if live:
            raise RuleError(
                "that funder still has active clients",
                hint="close or move their care first; a client cannot be left without a funder",
                context={"funder": funder.reference, "active_clients": str(live)},
            )
        draft = billing_reports.draft_invoice_for(database, funder.id)
        if draft is not None:
            raise RuleError(
                "that funder has a draft invoice waiting",
                hint=f"issue or void {draft.number} before closing the contract",
                context={"funder": funder.reference, "invoice": draft.number},
            )
    _set_status(
        database,
        clock,
        actor,
        entity="funder",
        row_id=funder.id,
        reference=funder.reference,
        was=str(funder.status),
        becomes=str(status),
        update=party_store.update_funder,
        reason=reason,
        requires_reason=status is FunderStatus.CLOSED,
    )
    return party_store.get_funder(database, funder.id)
