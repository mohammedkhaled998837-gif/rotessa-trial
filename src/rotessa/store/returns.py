"""Reading and writing the returned-medicine trail."""

from __future__ import annotations

from datetime import date

from rotessa.specs.enums import ReturnMethod
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import MedicineReturn
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, rows_between

_COLUMNS = (
    "id, client_id, medication_id, medicine, quantity, unit, returned_on, reason, "
    "received_by, method, created_at, created_by"
)


def to_record(row: RowLike) -> MedicineReturn:
    return MedicineReturn(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        medication_id=None if row["medication_id"] is None else str(row["medication_id"]),
        medicine=str(row["medicine"]),
        quantity=int(row["quantity"]),
        unit=str(row["unit"]),
        returned_on=day(row["returned_on"], column="returned_on"),
        reason=str(row["reason"]),
        received_by=str(row["received_by"]),
        method=ReturnMethod.parse(str(row["method"]), field="return.method"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, returned: MedicineReturn) -> None:
    insert_row(
        database,
        "medicine_returns",
        _COLUMNS,
        (
            returned.id,
            returned.client_id,
            returned.medication_id,
            returned.medicine,
            returned.quantity,
            returned.unit,
            store_day(returned.returned_on),
            returned.reason,
            returned.received_by,
            str(returned.method),
            store_instant(returned.created_at),
            returned.created_by,
        ),
    )


def for_client(database: Database, client_id: str) -> list[MedicineReturn]:
    """Every return on one client, newest first."""
    return owned_rows(
        database,
        table="medicine_returns",
        columns=_COLUMNS,
        owner_column="client_id",
        owner_id=client_id,
        order_by="returned_on DESC, medicine",
        convert=to_record,
    )


def between(database: Database, *, start: date, end: date) -> list[MedicineReturn]:
    """Returns recorded in a window, for the disposal log."""
    return rows_between(
        database,
        table="medicine_returns",
        columns=_COLUMNS,
        column="returned_on",
        start=store_day(start),
        end=store_day(end),
        order_by="returned_on, client_id, medicine",
        convert=to_record,
    )
