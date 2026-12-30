"""Reading and writing the reminders sent about invoices."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import ReminderChannel
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import InvoiceReminder
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, records

_COLUMNS = "id, invoice_id, sent_on, channel, note, created_at, created_by"


def to_record(row: RowLike) -> InvoiceReminder:
    return InvoiceReminder(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        sent_on=day(row["sent_on"], column="sent_on"),
        channel=ReminderChannel.parse(str(row["channel"]), field="reminder.channel"),
        note=str(row["note"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, reminder: InvoiceReminder) -> None:
    insert_row(
        database,
        "invoice_reminders",
        _COLUMNS,
        (
            reminder.id,
            reminder.invoice_id,
            store_day(reminder.sent_on),
            str(reminder.channel),
            reminder.note,
            store_instant(reminder.created_at),
            reminder.created_by,
        ),
    )


def for_invoice(database: Database, invoice_id: str) -> list[InvoiceReminder]:
    """Every reminder on one invoice, oldest first."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_reminders WHERE invoice_id = ? ORDER BY sent_on, id",
        (invoice_id,),
    )
    return records(rows, to_record)


def last_sent_on(database: Database, invoice_id: str, *, as_of: date = date.max) -> str | None:
    """The most recent day a reminder went out, as stored, or ``None``."""
    row = database.query_one(
        "SELECT MAX(sent_on) AS last FROM invoice_reminders WHERE invoice_id = ? AND sent_on <= ?",
        (invoice_id, as_of.isoformat()),
    )
    if row is None or row["last"] is None:
        return None
    return str(row["last"])


def between(database: Database, *, start: date, end: date) -> list[InvoiceReminder]:
    """Reminders sent in a window, for the pack."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_reminders WHERE sent_on >= ? AND sent_on <= ? "
        "ORDER BY sent_on, invoice_id",
        (start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


def sent_after_settlement(database: Database, *, start: date, end: date) -> list[Row]:
    """Every reminder sent in a window on an invoice the funder had already settled.

    A reminder asks for money that is owed. One sent after the payments add up to the invoice
    total chases a funder who has already paid, which reads to them as an agency that does not know
    its own ledger, and it is the complaint that follows a wrong chase.
    """
    return database.query_all(
        "SELECT r.id AS reminder_id, i.number AS number, f.reference AS funder, "
        "r.sent_on AS sent_on, i.total_cents AS total, "
        "(SELECT SUM(p.amount_cents) FROM payments p WHERE p.invoice_id = i.id) AS received "
        "FROM invoice_reminders r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.sent_on BETWEEN ? AND ? AND i.state <> 'void' "
        "AND (SELECT SUM(p.amount_cents) FROM payments p "
        "WHERE p.invoice_id = i.id) >= i.total_cents "
        "ORDER BY r.sent_on, i.number",
        (store_day(start), store_day(end)),
    )


def sent_on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every reminder sent in a window about an invoice that has been voided.

    A void invoice is one the agency withdrew: nothing is owed on it. A reminder about one chases a
    funder for money the agency has already said it is not owed, which reads as a ledger nobody is
    keeping.
    """
    return database.query_all(
        "SELECT r.id AS reminder_id, i.number AS number, f.reference AS funder, "
        "r.sent_on AS sent_on, i.total_cents AS total "
        "FROM invoice_reminders r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.sent_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY r.sent_on, i.number",
        (store_day(start), store_day(end)),
    )


def sent_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every reminder sent in a window before the invoice it chases was issued.

    A reminder asks a funder for money on an invoice they have received. One sent before the invoice
    went out chases a bill nobody has: the funder answers that they have nothing to pay, and the
    agency's own chase record is wrong from the first line.
    """
    return database.query_all(
        "SELECT r.id AS reminder_id, i.number AS number, f.reference AS funder, "
        "r.sent_on AS sent_on, i.issued_on AS issued_on "
        "FROM invoice_reminders r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.sent_on BETWEEN ? AND ? AND i.issued_on IS NOT NULL "
        "AND r.sent_on < i.issued_on "
        "ORDER BY r.sent_on, i.number",
        (store_day(start), store_day(end)),
    )


def sent_before_the_period_ended(database: Database, *, start: date, end: date) -> list[Row]:
    """Every reminder sent in a window before the period it bills had ended.

    An invoice bills a period of care, and a reminder asks for that money once the care is done. One
    sent while the period is still running chases a funder for care that has not been delivered yet,
    and the funder answers with a figure that is still moving.
    """
    return database.query_all(
        "SELECT r.id AS reminder_id, i.number AS number, f.reference AS funder, "
        "r.sent_on AS sent_on, i.period_end AS period_end "
        "FROM invoice_reminders r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.sent_on BETWEEN ? AND ? AND r.sent_on < i.period_end "
        "ORDER BY r.sent_on, i.number",
        (store_day(start), store_day(end)),
    )
