"""Disputes: the record of money a funder is holding back while they query it.

Only an open dispute changes a figure. Settling one either turns it into a credit
note or lets it fall back into what is owed, and either way the row keeps what
was argued and how it ended.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.errors import NotFoundError
from rotessa.store.coerce import day, instant, maybe_day, opt_str, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import InvoiceDispute
from rotessa.store.rows import RowLike
from rotessa.store.sql import records

_COLUMNS = (
    "id, invoice_id, amount_cents, reason, opened_on, resolved_on, outcome, note, "
    "created_at, created_by"
)


def to_record(row: RowLike) -> InvoiceDispute:
    return InvoiceDispute(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        amount_cents=int(str(row["amount_cents"])),
        reason=str(row["reason"]),
        opened_on=day(str(row["opened_on"]), column="invoice_disputes.opened_on"),
        resolved_on=maybe_day(opt_str(row, "resolved_on"), column="invoice_disputes.resolved_on"),
        outcome=opt_str(row, "outcome"),
        note=opt_str(row, "note"),
        created_at=instant(str(row["created_at"]), column="invoice_disputes.created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, dispute: InvoiceDispute) -> None:
    database.execute(
        f"INSERT INTO invoice_disputes ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            dispute.id,
            dispute.invoice_id,
            dispute.amount_cents,
            dispute.reason,
            store_day(dispute.opened_on),
            store_day(dispute.resolved_on),
            dispute.outcome,
            dispute.note,
            store_instant(dispute.created_at),
            dispute.created_by,
        ),
    )


def get(database: Database, dispute_id: str) -> InvoiceDispute:
    row = database.query_one(f"SELECT {_COLUMNS} FROM invoice_disputes WHERE id = ?", (dispute_id,))
    if row is None:
        raise NotFoundError("no such dispute", context={"dispute_id": dispute_id})
    return to_record(row)


def for_invoice(database: Database, invoice_id: str) -> list[InvoiceDispute]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_disputes WHERE invoice_id = ? ORDER BY opened_on, id",
        (invoice_id,),
    )
    return records(rows, to_record)


def open_total(database: Database, invoice_id: str) -> int:
    """The money on this invoice that is disputed and not yet settled."""
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM invoice_disputes "
        "WHERE invoice_id = ? AND resolved_on IS NULL",
        (invoice_id,),
    )


def settle(
    database: Database,
    *,
    dispute_id: str,
    outcome: str,
    resolved_on: date,
    note: str | None,
) -> None:
    database.execute(
        "UPDATE invoice_disputes SET resolved_on = ?, outcome = ?, note = ? WHERE id = ?",
        (store_day(resolved_on), outcome, note, dispute_id),
    )


def open_disputes(database: Database, *, as_of: date) -> list[InvoiceDispute]:
    """Every dispute still open on a day, oldest first.

    A dispute that settled before the day asked for is not open, whatever its invoice says, so the
    day is part of the question rather than something the caller filters afterwards.
    """
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_disputes "
        "WHERE opened_on <= ? AND (resolved_on IS NULL OR resolved_on > ?) ORDER BY opened_on, id",
        (as_of.isoformat(), as_of.isoformat()),
    )
    return records(rows, to_record)


def settled_between(database: Database, *, start: date, end: date) -> list[InvoiceDispute]:
    """Every dispute settled in a window, oldest settlement first.

    The window is the day each argument ended, not the day it opened: a report about
    outcomes is about the settlements a period made, and an argument that ran for two
    months belongs to the month it was decided.
    """
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_disputes "
        "WHERE resolved_on IS NOT NULL AND resolved_on >= ? AND resolved_on <= ? "
        "ORDER BY resolved_on, id",
        (start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


def opened_on_paid_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every dispute opened in a window on an invoice the funder has already paid.

    A dispute is money the funder is holding back while they query it. On an invoice already paid
    there is nothing left to hold back: either the payment landed against the wrong invoice, or the
    invoice was settled with a dispute still standing. The dispute then sits open for ever against a
    debt of zero.
    """
    return database.query_all(
        "SELECT d.id AS dispute_id, i.number AS number, f.reference AS funder, "
        "d.opened_on AS opened_on, d.amount_cents AS amount, d.reason AS reason, "
        "i.state AS state "
        "FROM invoice_disputes d JOIN invoices i ON i.id = d.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE d.opened_on BETWEEN ? AND ? AND i.state = 'paid' "
        "ORDER BY d.opened_on, i.number",
        (start.isoformat(), end.isoformat()),
    )


def opened_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every dispute opened in a window on an invoice that had not been issued yet.

    A funder queries an invoice after it arrives. A dispute dated before the invoice was issued is a
    date keyed in the wrong box: the query reads as answered before it could have been raised, and
    the money it holds leaves the due figure for a day the funder never saw the bill.
    """
    return database.query_all(
        "SELECT d.id AS dispute_id, i.number AS number, f.reference AS funder, "
        "d.amount_cents AS amount, d.opened_on AS opened_on, i.issued_on AS issued_on "
        "FROM invoice_disputes d JOIN invoices i ON i.id = d.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE d.opened_on BETWEEN ? AND ? AND d.opened_on < i.issued_on "
        "ORDER BY d.opened_on, i.number",
        (store_day(start), store_day(end)),
    )


def on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every dispute opened in a window on an invoice that has been voided.

    A void invoice is one the agency withdrew: nothing is owed on it, so nothing can be queried on
    it either. A dispute against one holds back money that is not being asked for, and the open
    query total reads as a funder withholding a debt that no longer exists.
    """
    return database.query_all(
        "SELECT d.id AS dispute_id, i.number AS number, f.reference AS funder, "
        "d.amount_cents AS amount, d.opened_on AS opened_on, d.reason AS reason "
        "FROM invoice_disputes d JOIN invoices i ON i.id = d.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE d.opened_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY d.opened_on, i.number",
        (store_day(start), store_day(end)),
    )


def resolved_before_opened(database: Database, *, start: date, end: date) -> list[Row]:
    """Every dispute opened in a window that records being resolved before it was opened.

    A query is opened when the funder raises it and resolved when they release the money. A record
    whose resolution comes first says the funder answered before they asked, and the days-to-settle
    report counts a negative number.
    """
    return database.query_all(
        "SELECT d.id AS dispute_id, i.number AS number, f.reference AS funder, "
        "d.amount_cents AS amount, d.opened_on AS opened_on, d.resolved_on AS resolved_on "
        "FROM invoice_disputes d JOIN invoices i ON i.id = d.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE d.opened_on BETWEEN ? AND ? AND d.resolved_on IS NOT NULL "
        "AND d.resolved_on < d.opened_on "
        "ORDER BY d.opened_on, i.number",
        (store_day(start), store_day(end)),
    )
