"""Reading and writing the risk register."""

from __future__ import annotations

from datetime import date

from rotessa.specs.enums import RiskKind, RiskLevel
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import ClientRisk
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, records

_COLUMNS = (
    "id, client_id, kind, level, assessment, assessed_on, review_due_on, created_at, created_by"
)


def to_record(row: RowLike) -> ClientRisk:
    return ClientRisk(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        kind=RiskKind.parse(str(row["kind"]), field="risk.kind"),
        level=RiskLevel.parse(str(row["level"]), field="risk.level"),
        assessment=str(row["assessment"]),
        assessed_on=day(row["assessed_on"], column="assessed_on"),
        review_due_on=day(row["review_due_on"], column="review_due_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, risk: ClientRisk) -> None:
    insert_row(
        database,
        "client_risks",
        _COLUMNS,
        (
            risk.id,
            risk.client_id,
            str(risk.kind),
            str(risk.level),
            risk.assessment,
            store_day(risk.assessed_on),
            store_day(risk.review_due_on),
            store_instant(risk.created_at),
            risk.created_by,
        ),
    )


def for_client(database: Database, client_id: str) -> list[ClientRisk]:
    """Every assessment on one client, newest first within each kind."""
    return owned_rows(
        database,
        table="client_risks",
        columns=_COLUMNS,
        owner_column="client_id",
        owner_id=client_id,
        order_by="kind, assessed_on DESC",
        convert=to_record,
    )


def latest_per_kind(database: Database, client_id: str) -> dict[RiskKind, ClientRisk]:
    """The assessment in force for each kind, which is the newest one made."""
    latest: dict[RiskKind, ClientRisk] = {}
    for risk in for_client(database, client_id):
        latest.setdefault(risk.kind, risk)
    return latest


def between(database: Database, *, start: date, end: date) -> list[ClientRisk]:
    """Assessments made in a window, for the pack."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM client_risks WHERE assessed_on >= ? AND assessed_on <= ? "
        "ORDER BY assessed_on, client_id, kind",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)
