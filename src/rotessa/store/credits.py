"""Credit notes: the record of why an invoice was reduced."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import CreditNote
from rotessa.store.rows import RowLike
from rotessa.store.sql import records

_COLUMNS = "id, invoice_id, amount_cents, reason, issued_on, created_at, created_by"


def to_record(row: RowLike) -> CreditNote:
    return CreditNote(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        amount_cents=int(row["amount_cents"]),
        reason=str(row["reason"]),
        issued_on=day(row["issued_on"], column="issued_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, note: CreditNote) -> None:
    database.execute(
        f"INSERT INTO credit_notes ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            note.id,
            note.invoice_id,
            note.amount_cents,
            note.reason,
            store_day(note.issued_on),
            store_instant(note.created_at),
            note.created_by,
        ),
    )


def for_invoice(database: Database, invoice_id: str) -> list[CreditNote]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM credit_notes WHERE invoice_id = ? ORDER BY issued_on, id",
        (invoice_id,),
    )
    return records(rows, to_record)


def total(database: Database, invoice_id: str) -> int:
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM credit_notes WHERE invoice_id = ?",
        (invoice_id,),
    )


def between(database: Database, *, start: date, end: date) -> list[CreditNote]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM credit_notes WHERE issued_on BETWEEN ? AND ? "
        "ORDER BY issued_on, id",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)


def between_by_funder(database: Database, *, start: date, end: date) -> list[Row]:
    """Credit notes in a window, added up per funder.

    The note itself names an invoice rather than a funder, so the join happens here
    rather than in a report that would then make a second trip per row.
    """
    return database.query_all(
        "SELECT f.reference AS funder, count(*) AS notes, sum(c.amount_cents) AS amount "
        "FROM credit_notes c "
        "JOIN invoices i ON i.id = c.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE c.issued_on BETWEEN ? AND ? "
        "GROUP BY f.reference ORDER BY sum(c.amount_cents) DESC, f.reference",
        (store_day(start), store_day(end)),
    )


def issued_on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every credit note issued in a window against an invoice that was voided.

    A void invoice asks for nothing, so a credit against it reduces nothing. The note still goes
    on the ledger: the funder is told a further reduction of a claim that does not exist, and the
    credit total the year-end reads is larger than the money ever owed.
    """
    return database.query_all(
        "SELECT c.id AS credit_id, i.number AS number, f.reference AS funder, "
        "c.issued_on AS issued_on, c.amount_cents AS amount, c.reason AS reason "
        "FROM credit_notes c JOIN invoices i ON i.id = c.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE c.issued_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY c.issued_on, i.number",
        (store_day(start), store_day(end)),
    )


def over_the_invoice_total(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice credited beyond what it asked for in a window of credit days.

    A credit concedes part of an invoice. Conceding more than the invoice asks for gives away
    money the funder never owed: the credit report counts it as a concession, and the invoice
    settles below zero.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.total_cents AS total, SUM(n.amount_cents) AS credited "
        "FROM credit_notes n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.issued_on BETWEEN ? AND ? AND i.state <> 'void' "
        "GROUP BY i.id HAVING SUM(n.amount_cents) > i.total_cents "
        "ORDER BY n.issued_on, i.number",
        (store_day(start), store_day(end)),
    )


def issued_before_the_invoice(database: Database, *, start: date, end: date) -> list[Row]:
    """Every credit issued in a window before the invoice it reduces was issued.

    A credit concedes part of an invoice the funder has received. One dated before the invoice went
    out reduces a bill nobody has seen: the funder is told a charge was dropped before it was made.
    """
    return database.query_all(
        "SELECT n.id AS credit_id, i.number AS number, f.reference AS funder, "
        "n.amount_cents AS amount, n.issued_on AS issued_on, i.issued_on AS invoice_issued_on "
        "FROM credit_notes n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.issued_on BETWEEN ? AND ? AND i.issued_on IS NOT NULL "
        "AND n.issued_on < i.issued_on "
        "ORDER BY n.issued_on, i.number",
        (store_day(start), store_day(end)),
    )


def issued_after_the_invoice_was_paid(database: Database, *, start: date, end: date) -> list[Row]:
    """Every credit issued in a window on an invoice the funder had already paid in full.

    A credit concedes part of a bill the funder owes. One issued on a bill already paid in full
    concedes money the agency is holding, so it becomes a refund owed back, and the credit report
    counts a concession on a debt that had already been settled.
    """
    return database.query_all(
        "SELECT n.id AS credit_id, i.number AS number, f.reference AS funder, "
        "n.amount_cents AS amount, n.issued_on AS issued_on, i.total_cents AS total, "
        "(SELECT SUM(p.amount_cents) FROM payments p WHERE p.invoice_id = i.id) AS received "
        "FROM credit_notes n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.issued_on BETWEEN ? AND ? AND i.state <> 'void' "
        "AND (SELECT SUM(p.amount_cents) FROM payments p WHERE p.invoice_id = i.id) "
        ">= i.total_cents "
        "ORDER BY n.issued_on, i.number",
        (store_day(start), store_day(end)),
    )
