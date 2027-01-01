"""Reading and writing the credentials a carer holds.

A credential is never edited. A renewal is a new row with a later issue date,
and the rows for one carer and one kind read newest first, so the current
clearance is always the first row and the history behind it is intact.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import CredentialKind
from rotessa.store.coerce import day, instant, maybe_day, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, records

_COLUMNS = "id, carer_id, kind, reference, issued_on, expires_on, note, created_at, created_by"


def to_record(row: RowLike) -> CarerCredential:
    return CarerCredential(
        id=str(row["id"]),
        carer_id=str(row["carer_id"]),
        kind=CredentialKind.parse(str(row["kind"]), field="credential.kind"),
        reference=str(row["reference"]),
        issued_on=day(row["issued_on"], column="issued_on"),
        expires_on=maybe_day(row["expires_on"], column="expires_on"),
        note=str(row["note"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, credential: CarerCredential) -> None:
    insert_row(
        database,
        "carer_credentials",
        _COLUMNS,
        (
            credential.id,
            credential.carer_id,
            str(credential.kind),
            credential.reference,
            store_day(credential.issued_on),
            None if credential.expires_on is None else store_day(credential.expires_on),
            credential.note,
            store_instant(credential.created_at),
            credential.created_by,
        ),
    )


def for_carer(database: Database, carer_id: str) -> list[CarerCredential]:
    """Every credential on one carer, newest issue first within each kind."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM carer_credentials WHERE carer_id = ? "
        "ORDER BY kind, issued_on DESC",
        (carer_id,),
    )
    return records(rows, to_record)


def latest_per_kind(database: Database, carer_id: str) -> dict[CredentialKind, CarerCredential]:
    """The credential in force for each kind, which is the newest one issued."""
    latest: dict[CredentialKind, CarerCredential] = {}
    for credential in for_carer(database, carer_id):
        latest.setdefault(credential.kind, credential)
    return latest


def expiring_between(database: Database, *, start: date, end: date) -> list[CarerCredential]:
    """Credentials whose expiry falls in a window, soonest first.

    A row superseded by a renewal is not returned: the question this answers is
    which clearances lapse, and a clearance already replaced has not lapsed.
    """
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM carer_credentials WHERE expires_on IS NOT NULL "
        "AND expires_on >= ? AND expires_on <= ? ORDER BY expires_on, carer_id",
        (store_day(start), store_day(end)),
    )
    candidates = records(rows, to_record)
    current: list[CarerCredential] = []
    for credential in candidates:
        latest = latest_per_kind(database, credential.carer_id).get(credential.kind)
        if latest is not None and latest.id == credential.id:
            current.append(credential)
    return current


def expiring_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every document issued in a window that ran out before the day it was issued.

    A document is issued on one day and runs out on a later one. A record whose expiry is before its
    issue date is a date keyed in the wrong box: the clearance reads as current while it has in fact
    already lapsed, and the carer keeps working on it.
    """
    return database.query_all(
        "SELECT d.id AS credential_id, d.carer_id AS carer, c.reference AS carer_reference, "
        "d.kind AS kind, d.issued_on AS issued_on, d.expires_on AS expires_on "
        "FROM carer_credentials d JOIN carers c ON c.id = d.carer_id "
        "WHERE d.issued_on BETWEEN ? AND ? AND d.expires_on IS NOT NULL "
        "AND d.expires_on < d.issued_on ORDER BY d.issued_on, c.reference",
        (store_day(start), store_day(end)),
    )


def latest_by_carer(database: Database) -> dict[str, dict[CredentialKind, CarerCredential]]:
    """Newest issue of each kind for each carer, in one read."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM (SELECT *, row_number() OVER "
        "(PARTITION BY carer_id, kind ORDER BY issued_on DESC) AS position "
        "FROM carer_credentials) WHERE position = 1"
    )
    result: dict[str, dict[CredentialKind, CarerCredential]] = {}
    for row in rows:
        credential = to_record(row)
        result.setdefault(credential.carer_id, {})[credential.kind] = credential
    return result
