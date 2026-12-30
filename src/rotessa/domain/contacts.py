"""The people to ring about a client, and which of them to ring first."""

from __future__ import annotations

from rotessa.domain.base import Clock, DuplicateError, InputError, journal, new_id
from rotessa.store import contacts as contact_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import ClientContact


def add_contact(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    name: str,
    telephone: str,
    actor: str,
    relationship: str = "",
    is_emergency: bool = False,
    note: str = "",
) -> ClientContact:
    """Record someone to ring about a client.

    The same number twice is refused rather than merged: two rows for one person
    means one of them goes stale, and the stale one is the number somebody dials
    at three in the morning.
    """
    client = party_store.get_client(database, client_id)
    cleaned_name = name.strip()
    cleaned_number = telephone.strip()
    if not cleaned_name:
        raise InputError("a contact needs a name", context={"field": "name"})
    if not cleaned_number:
        raise InputError(
            "a contact needs a telephone number",
            hint="a name with no number is no use at the door",
            context={"field": "telephone"},
        )
    for existing in contact_store.for_client(database, client.id):
        if existing.telephone == cleaned_number:
            raise DuplicateError(
                f"{existing.name} is already the contact on {cleaned_number}",
                hint="update that contact instead of adding a second one",
                context={"client": client.reference, "telephone": cleaned_number},
            )
    contact = ClientContact(
        id=new_id("con", instant=clock.now()),
        client_id=client.id,
        name=cleaned_name,
        relationship=relationship.strip(),
        telephone=cleaned_number,
        is_emergency=is_emergency,
        note=note.strip(),
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        contact_store.insert(database, contact)
        journal(
            database,
            clock,
            actor,
            action="client.contact",
            entity="client",
            entity_id=client.id,
            detail={
                "reference": client.reference,
                "relationship": contact.relationship,
                "emergency": is_emergency,
            },
        )
    return contact


def contacts(database: Database, client_id: str) -> list[ClientContact]:
    """Everyone to ring about one client, the emergency contact first."""
    party_store.get_client(database, client_id)
    return contact_store.for_client(database, client_id)


def emergency_contact(database: Database, client_id: str) -> ClientContact | None:
    """The person to ring in an emergency, if the client has one on record."""
    for contact in contact_store.for_client(database, client_id):
        if contact.is_emergency:
            return contact
    return None
