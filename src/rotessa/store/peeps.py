"""Reading and writing the evacuation plans."""

from __future__ import annotations

from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Peep
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row

_COLUMNS = (
    "id, client_id, exits, key_access, lives_alone, contact_name, contact_phone, "
    "mobility_needs, reviewed_on, created_at, created_by"
)


def to_record(row: RowLike) -> Peep:
    return Peep(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        exits=str(row["exits"]),
        key_access=str(row["key_access"]),
        lives_alone=bool(row["lives_alone"]),
        contact_name=str(row["contact_name"]),
        contact_phone=str(row["contact_phone"]),
        mobility_needs=str(row["mobility_needs"]),
        reviewed_on=day(row["reviewed_on"], column="reviewed_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def for_client(database: Database, client_id: str) -> Peep | None:
    row = database.query_one(f"SELECT {_COLUMNS} FROM peeps WHERE client_id = ?", (client_id,))
    return None if row is None else to_record(row)


def replace(database: Database, peep: Peep) -> None:
    """Write the plan a client has now, replacing whatever was there."""
    database.execute("DELETE FROM peeps WHERE client_id = ?", (peep.client_id,))
    insert_row(
        database,
        "peeps",
        _COLUMNS,
        (
            peep.id,
            peep.client_id,
            peep.exits,
            peep.key_access,
            int(peep.lives_alone),
            peep.contact_name,
            peep.contact_phone,
            peep.mobility_needs,
            store_day(peep.reviewed_on),
            store_instant(peep.created_at),
            peep.created_by,
        ),
    )


def all_plans(database: Database) -> list[Peep]:
    rows = database.query_all(f"SELECT {_COLUMNS} FROM peeps ORDER BY reviewed_on")
    return [to_record(row) for row in rows]
