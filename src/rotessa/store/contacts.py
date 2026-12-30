"""Reading and writing the people to ring about a client."""

from __future__ import annotations

from rotessa.store.coerce import flag, instant, store_flag, store_instant
from rotessa.store.database import Database
from rotessa.store.records import ClientContact
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows

_COLUMNS = (
    "id, client_id, name, relationship, telephone, is_emergency, note, created_at, created_by"
)


def to_record(row: RowLike) -> ClientContact:
    return ClientContact(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        name=str(row["name"]),
        relationship=str(row["relationship"]),
        telephone=str(row["telephone"]),
        is_emergency=flag(row["is_emergency"], column="is_emergency"),
        note=str(row["note"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, contact: ClientContact) -> None:
    insert_row(
        database,
        "client_contacts",
        _COLUMNS,
        (
            contact.id,
            contact.client_id,
            contact.name,
            contact.relationship,
            contact.telephone,
            store_flag(contact.is_emergency),
            contact.note,
            store_instant(contact.created_at),
            contact.created_by,
        ),
    )


def for_client(database: Database, client_id: str) -> list[ClientContact]:
    """Every contact on one client, the emergency contact first."""
    return owned_rows(
        database,
        table="client_contacts",
        columns=_COLUMNS,
        owner_column="client_id",
        owner_id=client_id,
        order_by="is_emergency DESC, name",
        convert=to_record,
    )
