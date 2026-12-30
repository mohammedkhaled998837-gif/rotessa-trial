"""Funders, clients and their care plans."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from rotessa.errors import InputError, NotFoundError
from rotessa.specs.enums import ClientStatus, FunderStatus
from rotessa.store import coerce, pricing
from rotessa.store.database import Database
from rotessa.store.records import Client, Funder
from rotessa.store.rows import RowLike
from rotessa.store.sql import (
    assign_clause,
    checked_columns,
    filters,
    insert_row,
    like_pattern,
    limit_clause,
    limit_parameters,
)

_FUNDER_COLUMNS = (
    "id, reference, name, hourly_rate_cents, funded_minutes_per_week, payment_terms_days, "
    "status, arrears_limit_cents, retained_bp, created_at, updated_at"
)
_CLIENT_COLUMNS = (
    "id, reference, name, funder_id, address_line1, city, postcode, telephone, risk_flags, "
    "access_notes, pets, status, created_at, updated_at"
)

_FUNDER_UPDATABLE = frozenset(
    {
        "name",
        "funded_minutes_per_week",
        "payment_terms_days",
        "status",
        "arrears_limit_cents",
        "retained_bp",
        "updated_at",
    }
)
_CLIENT_UPDATABLE = frozenset(
    {
        "name",
        "address_line1",
        "city",
        "postcode",
        "telephone",
        "risk_flags",
        "access_notes",
        "pets",
        "status",
        "updated_at",
    }
)


def funder_to_record(row: RowLike) -> Funder:
    funded = row["funded_minutes_per_week"]
    return Funder(
        id=str(row["id"]),
        reference=str(row["reference"]),
        name=str(row["name"]),
        hourly_rate_cents=int(str(row["hourly_rate_cents"])),
        funded_minutes_per_week=None if funded is None else int(str(funded)),
        payment_terms_days=int(str(row["payment_terms_days"])),
        status=FunderStatus.parse(str(row["status"]), field="funder.status"),
        arrears_limit_cents=int(str(row["arrears_limit_cents"])),
        retained_bp=int(str(row["retained_bp"])),
        created_at=coerce.instant(str(row["created_at"]), column="funders.created_at"),
        updated_at=coerce.instant(str(row["updated_at"]), column="funders.updated_at"),
    )


def insert_funder(database: Database, funder: Funder) -> None:
    insert_row(
        database,
        "funders",
        _FUNDER_COLUMNS,
        (
            funder.id,
            funder.reference,
            funder.name,
            funder.hourly_rate_cents,
            funder.funded_minutes_per_week,
            funder.payment_terms_days,
            str(funder.status),
            funder.arrears_limit_cents,
            funder.retained_bp,
            coerce.store_instant(funder.created_at),
            coerce.store_instant(funder.updated_at),
        ),
    )


def get_funder(database: Database, funder_id: str) -> Funder:
    row = database.query_one(f"SELECT {_FUNDER_COLUMNS} FROM funders WHERE id = ?", (funder_id,))
    if row is None:
        raise NotFoundError("no such funder", context={"funder_id": funder_id})
    return funder_to_record(row)


def find_funder(database: Database, reference: str) -> Funder | None:
    row = database.query_one(
        f"SELECT {_FUNDER_COLUMNS} FROM funders WHERE reference = ?", (reference.strip().upper(),)
    )
    return None if row is None else funder_to_record(row)


def list_funders(
    database: Database, *, limit: int | None = None, as_of: date | None = None
) -> list[Funder]:
    rows = database.query_all(
        f"SELECT {_FUNDER_COLUMNS} FROM funders ORDER BY reference{limit_clause(limit)}",
        limit_parameters(limit),
    )
    found = [funder_to_record(row) for row in rows]
    return found if as_of is None else [pricing.funder_on(database, f, as_of) for f in found]


def client_to_record(row: RowLike) -> Client:
    return Client(
        id=str(row["id"]),
        reference=str(row["reference"]),
        name=str(row["name"]),
        funder_id=str(row["funder_id"]),
        address_line1=None if row["address_line1"] is None else str(row["address_line1"]),
        city=coerce.opt_str(row, "city"),
        postcode=coerce.opt_str(row, "postcode"),
        telephone=coerce.opt_str(row, "telephone"),
        risk_flags=str(row["risk_flags"]),
        access_notes=str(row["access_notes"]),
        pets=str(row["pets"]),
        status=ClientStatus.parse(str(row["status"]), field="client.status"),
        created_at=coerce.instant(str(row["created_at"]), column="clients.created_at"),
        updated_at=coerce.instant(str(row["updated_at"]), column="clients.updated_at"),
    )


def insert_client(database: Database, client: Client) -> None:
    insert_row(
        database,
        "clients",
        _CLIENT_COLUMNS,
        (
            client.id,
            client.reference,
            client.name,
            client.funder_id,
            coerce.text_or_none(client.address_line1),
            coerce.text_or_none(client.city),
            coerce.text_or_none(client.postcode),
            coerce.text_or_none(client.telephone),
            client.risk_flags,
            client.access_notes,
            client.pets,
            str(client.status),
            coerce.store_instant(client.created_at),
            coerce.store_instant(client.updated_at),
        ),
    )


def get_client(database: Database, client_id: str) -> Client:
    row = database.query_one(f"SELECT {_CLIENT_COLUMNS} FROM clients WHERE id = ?", (client_id,))
    if row is None:
        raise NotFoundError("no such client", context={"client_id": client_id})
    return client_to_record(row)


def find_client(database: Database, reference: str) -> Client | None:
    row = database.query_one(
        f"SELECT {_CLIENT_COLUMNS} FROM clients WHERE reference = ?", (reference.strip().upper(),)
    )
    return None if row is None else client_to_record(row)


def list_clients(
    database: Database,
    *,
    funder_id: str | None = None,
    status: ClientStatus | None = None,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> list[Client]:
    clauses, parameters = filters(limit)
    if funder_id is not None:
        clauses.append("funder_id = ?")
        parameters.append(funder_id)
    if status is not None:
        clauses.append("status = ?")
        parameters.append(str(status))
    if search is not None and search.strip():
        clauses.append("(name LIKE ? ESCAPE '\\' OR reference LIKE ? ESCAPE '\\')")
        pattern = like_pattern(search.strip())
        parameters.extend([pattern, pattern])
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    # SQLite needs a LIMIT before OFFSET, and -1 is how it says "no limit".
    parameters.extend([-1 if limit is None else limit, offset])
    rows = database.query_all(
        f"SELECT {_CLIENT_COLUMNS} FROM clients{where} ORDER BY reference LIMIT ? OFFSET ?",
        tuple(parameters),
    )
    return [client_to_record(row) for row in rows]


def update_client(database: Database, client_id: str, changes: Mapping[str, object]) -> None:
    columns = checked_columns(changes, _CLIENT_UPDATABLE)
    values = [changes[column] for column in columns]
    database.execute(
        f"UPDATE clients SET {assign_clause(columns)} WHERE id = ?", (*values, client_id)
    )


def update_funder(database: Database, funder_id: str, changes: Mapping[str, object]) -> None:
    columns = checked_columns(changes, _FUNDER_UPDATABLE)
    if {"funded_minutes_per_week", "retained_bp"}.intersection(columns) and database.query_one(
        """SELECT 1 FROM funder_pricing_changes WHERE funder_id = ?
           UNION ALL SELECT 1 FROM invoices WHERE funder_id = ?
           UNION ALL SELECT 1 FROM visits v JOIN clients c ON v.client_id = c.id
           WHERE c.funder_id = ? AND v.state = 'completed' LIMIT 1""",
        (funder_id, funder_id, funder_id),
    ):
        raise InputError("change agreed terms with a dated retention or cap")
    values = [changes[column] for column in columns]
    database.execute(
        f"UPDATE funders SET {assign_clause(columns)} WHERE id = ?", (*values, funder_id)
    )


def find_client_by_name(database: Database, name: str) -> list[Client]:
    """Every client whose name matches, ignoring case and surrounding space."""
    rows = database.query_all(
        f"SELECT {_CLIENT_COLUMNS} FROM clients WHERE lower(name) = lower(?) ORDER BY reference",
        (name.strip(),),
    )
    return [client_to_record(row) for row in rows]


def find_funder_by_name(database: Database, name: str) -> list[Funder]:
    """Every funder whose name matches, ignoring case and surrounding space."""
    rows = database.query_all(
        f"SELECT {_FUNDER_COLUMNS} FROM funders WHERE lower(name) = lower(?) ORDER BY reference",
        (name.strip(),),
    )
    return [funder_to_record(row) for row in rows]


def count_clients(database: Database, *, funder_id: str, status: ClientStatus | None = None) -> int:
    """How many clients a funder has in a state, counted by the database.

    A guard that refuses to close a contract because clients are still on it has to count every
    client. Counting a page of them would let a contract close with care still attached.
    """
    if status is None:
        row = database.query_one(
            "SELECT COUNT(*) AS total FROM clients WHERE funder_id = ?", (funder_id,)
        )
    else:
        row = database.query_one(
            "SELECT COUNT(*) AS total FROM clients WHERE funder_id = ? AND status = ?",
            (funder_id, str(status)),
        )
    return 0 if row is None else int(row["total"] or 0)


def find_funder_any(database: Database, text: str) -> Funder | None:
    """A funder by its reference, its id, or its name when the name is unambiguous.

    A desk copies whichever identifier it has: the reference off the invoice, the id out of a
    script, or the name off the contract. A filter that accepts only one of them silently
    returns nothing for the others, which reads as "this funder has no invoices".
    """
    found = find_funder(database, text)
    if found is not None:
        return found
    row = database.query_one(f"SELECT {_FUNDER_COLUMNS} FROM funders WHERE id = ?", (text.strip(),))
    if row is not None:
        return funder_to_record(row)
    by_name = find_funder_by_name(database, text)
    return by_name[0] if len(by_name) == 1 else None


def find_client_any(database: Database, text: str) -> Client | None:
    """A client by its reference, its id, or its name when the name is unambiguous."""
    found = find_client(database, text)
    if found is not None:
        return found
    row = database.query_one(f"SELECT {_CLIENT_COLUMNS} FROM clients WHERE id = ?", (text.strip(),))
    if row is not None:
        return client_to_record(row)
    by_name = find_client_by_name(database, text)
    return by_name[0] if len(by_name) == 1 else None
