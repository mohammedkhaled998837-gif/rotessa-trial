"""The dated parts of a payment schedule a funder agreed to."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Instalment
from rotessa.store.rows import RowLike
from rotessa.store.sql import records

_COLUMNS = "id, invoice_id, sequence, amount_cents, due_on, created_at, created_by"


def to_record(row: RowLike) -> Instalment:
    return Instalment(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        sequence=int(row["sequence"]),
        amount_cents=int(row["amount_cents"]),
        due_on=day(row["due_on"], column="due_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, instalment: Instalment) -> None:
    database.execute(
        f"INSERT INTO invoice_instalments ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            instalment.id,
            instalment.invoice_id,
            instalment.sequence,
            instalment.amount_cents,
            store_day(instalment.due_on),
            store_instant(instalment.created_at),
            instalment.created_by,
        ),
    )


def for_invoice(database: Database, invoice_id: str) -> list[Instalment]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_instalments WHERE invoice_id = ? ORDER BY sequence",
        (invoice_id,),
    )
    return records(rows, to_record)


def total(database: Database, invoice_id: str) -> int:
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM invoice_instalments WHERE invoice_id = ?",
        (invoice_id,),
    )


def due_between(database: Database, *, start: date, end: date) -> list[Instalment]:
    """Every instalment falling due in a window, soonest first.

    A schedule is read as a shape, so this returns the parts whatever became of them; what has been
    paid is the payment record's question, not this one.
    """
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_instalments "
        "WHERE due_on >= ? AND due_on <= ? ORDER BY due_on, invoice_id, sequence",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)


def due_by(database: Database, *, as_of: date) -> list[tuple[Instalment, str, str]]:
    """Instalments due by a date, with the invoice number and funder beside them.

    A schedule is only useful with the two names on it: the person reading it is
    deciding who to ring, and an invoice id answers nothing.
    """
    rows = database.query_all(
        "SELECT s.id AS id, s.invoice_id AS invoice_id, s.sequence AS sequence, "
        "       s.amount_cents AS amount_cents, s.due_on AS due_on, "
        "       s.created_at AS created_at, s.created_by AS created_by, "
        "       i.number AS number, f.reference AS funder "
        "FROM invoice_instalments s "
        "JOIN invoices i ON i.id = s.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE s.due_on <= ? AND i.state IN ('issued', 'part_paid') "
        "ORDER BY s.due_on, f.reference, i.number, s.sequence",
        (store_day(as_of),),
    )
    return [(to_record(row), str(row["number"]), str(row["funder"])) for row in rows]


def clear(database: Database, invoice_id: str) -> int:
    """Remove every part of a schedule and say how many there were."""
    parts = len(for_invoice(database, invoice_id))
    database.execute("DELETE FROM invoice_instalments WHERE invoice_id = ?", (invoice_id,))
    return parts


def due_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every instalment due in a window on an invoice that had not been issued yet.

    An instalment is a share of an invoice, and its due day comes after the invoice was issued. One
    due before that day asks the funder for money against a bill they have not received: the
    collection report counts it as due and the reminder chases it.
    """
    return database.query_all(
        "SELECT n.id AS instalment_id, i.number AS number, f.reference AS funder, "
        "n.sequence AS sequence, n.amount_cents AS amount, n.due_on AS due_on, "
        "i.issued_on AS issued_on "
        "FROM invoice_instalments n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.due_on BETWEEN ? AND ? AND n.due_on < i.issued_on "
        "ORDER BY n.due_on, i.number, n.sequence",
        (store_day(start), store_day(end)),
    )


def over_the_invoice_total(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice whose instalments add up to more than the invoice asks for in a window.

    The instalments are the schedule the funder agreed to settle an invoice by, so they add up to
    its total. A schedule that adds up to more asks the funder for money the invoice does not: the
    collection report counts it as due, and the funder's own ledger disagrees.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.total_cents AS total, SUM(n.amount_cents) AS scheduled "
        "FROM invoice_instalments n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.due_on BETWEEN ? AND ? AND i.state <> 'void' "
        "GROUP BY i.id HAVING SUM(n.amount_cents) > i.total_cents "
        "ORDER BY MIN(n.due_on), i.number",
        (store_day(start), store_day(end)),
    )


def on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every instalment due in a window on an invoice that has been voided.

    A void invoice is one the agency withdrew: nothing is owed on it. An instalment still scheduled
    against it is a collection the ledger will chase, and the funder is asked for money on a bill
    that no longer exists.
    """
    return database.query_all(
        "SELECT n.id AS instalment_id, i.number AS number, f.reference AS funder, "
        "n.sequence AS sequence, n.amount_cents AS amount, n.due_on AS due_on "
        "FROM invoice_instalments n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.due_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY n.due_on, i.number, n.sequence",
        (store_day(start), store_day(end)),
    )


def under_the_invoice_total(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice whose instalments add up to less than the invoice asks for.

    The instalments are the schedule the funder agreed to settle an invoice by, so they add up to
    its total. A schedule that adds up to less leaves a balance nobody has a day to collect on: the
    collection report stops at the last instalment and the rest is never chased.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.total_cents AS total, SUM(n.amount_cents) AS scheduled "
        "FROM invoice_instalments n JOIN invoices i ON i.id = n.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE n.due_on BETWEEN ? AND ? AND i.state <> 'void' "
        "GROUP BY i.id HAVING SUM(n.amount_cents) < i.total_cents "
        "ORDER BY MIN(n.due_on), i.number",
        (store_day(start), store_day(end)),
    )
