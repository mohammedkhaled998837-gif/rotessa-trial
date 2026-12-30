"""Reading and writing the weeks of rota that were published."""

from __future__ import annotations

from datetime import date

from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import RotaPublication
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row

_COLUMNS = "id, week_start, note, published_at, published_by"


def to_record(row: RowLike) -> RotaPublication:
    return RotaPublication(
        id=str(row["id"]),
        week_start=day(row["week_start"], column="week_start"),
        note=str(row["note"]),
        published_at=instant(row["published_at"], column="published_at"),
        published_by=str(row["published_by"]),
    )


def insert(database: Database, publication: RotaPublication) -> None:
    insert_row(
        database,
        "rota_publications",
        _COLUMNS,
        (
            publication.id,
            store_day(publication.week_start),
            publication.note,
            store_instant(publication.published_at),
            publication.published_by,
        ),
    )


def for_week(database: Database, week_start: date) -> RotaPublication | None:
    row = database.query_one(
        f"SELECT {_COLUMNS} FROM rota_publications WHERE week_start = ?",
        (store_day(week_start),),
    )
    return None if row is None else to_record(row)
