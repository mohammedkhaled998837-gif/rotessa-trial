"""Write-offs: the balances the agency decided not to collect."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import WriteOff
from rotessa.store.rows import RowLike
from rotessa.store.sql import records

_COLUMNS = "id, invoice_id, amount_cents, reason, written_off_on, created_at, created_by"


def to_record(row: RowLike) -> WriteOff:
    return WriteOff(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        amount_cents=int(row["amount_cents"]),
        reason=str(row["reason"]),
        written_off_on=day(row["written_off_on"], column="written_off_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, write_off: WriteOff) -> None:
    database.execute(
        f"INSERT INTO invoice_write_offs ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            write_off.id,
            write_off.invoice_id,
            write_off.amount_cents,
            write_off.reason,
            store_day(write_off.written_off_on),
            store_instant(write_off.created_at),
            write_off.created_by,
        ),
    )


def for_invoice(database: Database, invoice_id: str) -> list[WriteOff]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_write_offs WHERE invoice_id = ? "
        # Two write-offs decided the same day share a date and an instant, so the
        # row order is what says which came first.
        "ORDER BY written_off_on, rowid",
        (invoice_id,),
    )
    return records(rows, to_record)


def total(database: Database, invoice_id: str) -> int:
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM invoice_write_offs WHERE invoice_id = ?",
        (invoice_id,),
    )


def between(database: Database, *, start: date, end: date) -> list[WriteOff]:
    """Every write-off decided in a window, which is what a period report asks."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_write_offs WHERE written_off_on BETWEEN ? AND ? "
        "ORDER BY written_off_on, id",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)


def between_with_invoice(database: Database, *, start: date, end: date) -> list[Row]:
    """Every write-off decided in a window, with the invoice and funder it names.

    A period report has to say whose balance was given up on, and the ids are of
    no use to the person reading it, so the join happens here rather than in the
    domain layer where it would be a second trip per row.
    """
    return database.query_all(
        "SELECT w.written_off_on AS written_off_on, w.amount_cents AS amount_cents, "
        "       w.reason AS reason, w.created_by AS created_by, i.number AS number, "
        "       f.reference AS funder "
        "FROM invoice_write_offs w "
        "JOIN invoices i ON i.id = w.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE w.written_off_on BETWEEN ? AND ? "
        "ORDER BY w.written_off_on, w.rowid",
        (store_day(start), store_day(end)),
    )


def over_the_invoice_total(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice given up on beyond what it asked for in a window of write-off days.

    A write-off says the agency will not collect part of an invoice. More given up than the invoice
    asks for is money written off that was never owed: the loss reads larger than the debt, and the
    margin report carries it.
    """
    return database.query_all(
        "SELECT w.id AS write_off_id, i.id AS invoice_id, i.number AS number, "
        "f.reference AS funder, i.total_cents AS total, SUM(w.amount_cents) AS written_off "
        "FROM invoice_write_offs w JOIN invoices i ON i.id = w.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE w.written_off_on BETWEEN ? AND ? AND i.state <> 'void' "
        "GROUP BY i.id HAVING SUM(w.amount_cents) > i.total_cents "
        "ORDER BY w.written_off_on, i.number",
        (store_day(start), store_day(end)),
    )


def on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every write-off recorded in a window against an invoice that has been voided.

    A void invoice is one the agency withdrew: nothing is owed on it, so nothing can be given up on
    it either. A write-off against one adds a loss to the books that the debt never carried, and the
    margin report counts it.
    """
    return database.query_all(
        "SELECT w.id AS write_off_id, i.number AS number, f.reference AS funder, "
        "w.amount_cents AS amount, w.written_off_on AS written_off_on, w.reason AS reason "
        "FROM invoice_write_offs w JOIN invoices i ON i.id = w.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE w.written_off_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY w.written_off_on, i.number",
        (store_day(start), store_day(end)),
    )


def recorded_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every write-off recorded in a window before its invoice was issued.

    A write-off says the agency gave up on part of an invoice the funder has. One dated before the
    invoice went out gives up on a debt that was never asked for, and the loss lands in the month
    before the charge that caused it.
    """
    return database.query_all(
        "SELECT w.id AS write_off_id, i.number AS number, f.reference AS funder, "
        "w.amount_cents AS amount, w.written_off_on AS written_off_on, "
        "i.issued_on AS issued_on "
        "FROM invoice_write_offs w JOIN invoices i ON i.id = w.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE w.written_off_on BETWEEN ? AND ? AND i.issued_on IS NOT NULL "
        "AND w.written_off_on < i.issued_on "
        "ORDER BY w.written_off_on, i.number",
        (store_day(start), store_day(end)),
    )


def recorded_after_the_invoice_was_paid(database: Database, *, start: date, end: date) -> list[Row]:
    """Every write-off in a window on an invoice the funder had already settled in full.

    A write-off says the agency gave up on money it could not collect. One booked on an invoice that
    was already paid in full writes off a debt that no longer exists, and the loss lands on a month
    whose cash already arrived.
    """
    return database.query_all(
        "SELECT w.id AS write_off_id, i.number AS number, f.reference AS funder, "
        "w.amount_cents AS amount, w.written_off_on AS written_off_on, "
        "(SELECT SUM(p.amount_cents) FROM payments p WHERE p.invoice_id = i.id) AS received, "
        "i.total_cents AS total "
        "FROM invoice_write_offs w JOIN invoices i ON i.id = w.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE w.written_off_on BETWEEN ? AND ? AND i.state <> 'void' "
        "AND (SELECT SUM(p.amount_cents) FROM payments p WHERE p.invoice_id = i.id) "
        ">= i.total_cents "
        "ORDER BY w.written_off_on, i.number",
        (store_day(start), store_day(end)),
    )
