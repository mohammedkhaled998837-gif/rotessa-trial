"""Money sent back to a funder."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.errors import NotFoundError
from rotessa.store.billing import (
    DISPUTED_SUBQUERY,
    DUE_EXPRESSION,
    PAID_SUBQUERY,
    WRITTEN_OFF_SUBQUERY,
)
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Refund
from rotessa.store.rows import RowLike
from rotessa.store.sql import records

#: What may still be sent back: money received and not already returned. A refund
#: returns money the agency is holding, so the invoice owes it again afterwards,
#: which is why this figure is bounded by the payments rather than by the claim.
REFUNDABLE_EXPRESSION = "max(0, coalesce(p.paid, 0) - coalesce(r.refunded, 0))"

_COLUMNS = "id, invoice_id, amount_cents, reason, refunded_on, created_at, created_by"


def to_record(row: RowLike) -> Refund:
    return Refund(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        amount_cents=int(row["amount_cents"]),
        reason=str(row["reason"]),
        refunded_on=day(row["refunded_on"], column="refunded_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, refund: Refund) -> None:
    database.execute(
        f"INSERT INTO invoice_refunds ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            refund.id,
            refund.invoice_id,
            refund.amount_cents,
            refund.reason,
            store_day(refund.refunded_on),
            store_instant(refund.created_at),
            refund.created_by,
        ),
    )


def for_invoice(database: Database, invoice_id: str) -> list[Refund]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM invoice_refunds WHERE invoice_id = ? ORDER BY refunded_on, rowid",
        (invoice_id,),
    )
    return records(rows, to_record)


def total(database: Database, invoice_id: str) -> int:
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM invoice_refunds WHERE invoice_id = ?",
        (invoice_id,),
    )


def between_with_invoice(database: Database, *, start: date, end: date) -> list[Row]:
    """Every refund sent in a window, with the invoice number and the funder."""
    return database.query_all(
        "SELECT r.refunded_on AS refunded_on, r.amount_cents AS amount_cents, "
        "       r.reason AS reason, r.created_by AS created_by, i.number AS number, "
        "       f.reference AS funder "
        "FROM invoice_refunds r "
        "JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.refunded_on BETWEEN ? AND ? "
        "ORDER BY r.refunded_on, r.rowid",
        (store_day(start), store_day(end)),
    )


#: Money already sent back on an invoice, joined only where the overpaid figure
#: is asked for.
REFUNDED_SUBQUERY = (
    "(SELECT invoice_id, sum(amount_cents) AS refunded FROM invoice_refunds GROUP BY invoice_id)"
)


def refundable(database: Database, invoice_id: str) -> int:
    """What may still be sent back: money received less refunds already made."""
    row = database.query_one(
        f"SELECT {REFUNDABLE_EXPRESSION} AS refundable FROM invoices i "
        f"LEFT JOIN {PAID_SUBQUERY} p ON p.invoice_id = i.id "
        f"LEFT JOIN {REFUNDED_SUBQUERY} r ON r.invoice_id = i.id WHERE i.id = ?",
        (invoice_id,),
    )
    if row is None:
        raise NotFoundError("no such invoice", context={"invoice_id": invoice_id})
    return int(str(row["refundable"]))


def balance_after_refund(database: Database, invoice_id: str) -> int:
    """What the invoice owes once the refunds already made are counted.

    ``billing.outstanding`` cannot answer this: it decides by the invoice's state,
    and an invoice that was paid before the refund still says paid. The figure
    itself is the due expression, which already nets refunds off the payments.
    """
    row = database.query_one(
        f"SELECT {DUE_EXPRESSION} AS due FROM invoices i "
        f"LEFT JOIN {PAID_SUBQUERY} p ON p.invoice_id = i.id "
        f"LEFT JOIN {DISPUTED_SUBQUERY} d ON d.invoice_id = i.id "
        f"LEFT JOIN {WRITTEN_OFF_SUBQUERY} w ON w.invoice_id = i.id "
        f"LEFT JOIN {REFUNDED_SUBQUERY} r ON r.invoice_id = i.id WHERE i.id = ?",
        (invoice_id,),
    )
    if row is None:
        raise NotFoundError("no such invoice", context={"invoice_id": invoice_id})
    return int(str(row["due"]))


def sent_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Refunds sent in a window, by day, for the cash view."""
    return database.query_all(
        "SELECT refunded_on AS day_on, sum(amount_cents) AS amount FROM invoice_refunds "
        "WHERE refunded_on BETWEEN ? AND ? GROUP BY refunded_on ORDER BY refunded_on",
        (store_day(start), store_day(end)),
    )


def sent_after_write_off(database: Database, *, start: date, end: date) -> list[Row]:
    """Every refund sent in a window on an invoice that was written off.

    Writing an invoice off is the agency deciding not to collect the rest of it. Sending money back
    on the same invoice is the opposite decision taken on the same debt, and the two together are a
    ledger nobody can read: the funder was told the balance was gone and then handed cash.
    """
    return database.query_all(
        "SELECT r.id AS refund_id, i.number AS number, f.reference AS funder, "
        "r.refunded_on AS refunded_on, r.amount_cents AS amount_cents, r.reason AS reason "
        "FROM invoice_refunds r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.refunded_on BETWEEN ? AND ? AND i.state = 'written_off' "
        "ORDER BY r.refunded_on, i.number",
        (store_day(start), store_day(end)),
    )


def more_than_received(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice that had more money sent back on it than it ever took in.

    A refund returns money the funder paid. Sending back more than was received is paying out money
    the agency never had: it happens when a refund is keyed twice, when a credit is refunded as well
    as applied, or when the wrong invoice is picked.
    """
    return database.query_all(
        "SELECT i.number AS number, f.reference AS funder, "
        "coalesce(max(p.received), 0) AS received, sum(r.amount_cents) AS refunded, "
        "max(r.refunded_on) AS last_refund "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "JOIN invoice_refunds r ON r.invoice_id = i.id "
        "LEFT JOIN (SELECT invoice_id, sum(amount_cents) AS received FROM payments "
        "GROUP BY invoice_id) p ON p.invoice_id = i.id "
        "WHERE r.refunded_on BETWEEN ? AND ? "
        "GROUP BY i.id HAVING coalesce(sum(r.amount_cents), 0) > coalesce(max(p.received), 0) "
        "ORDER BY i.number",
        (store_day(start), store_day(end)),
    )


def refunded_before_payment(database: Database, *, start: date, end: date) -> list[Row]:
    """Every refund in a window that went back before the invoice took any money.

    A refund returns money the funder has already paid. One dated before the first receipt on its
    invoice returns money that never arrived: the refund reads as settled and the cash report counts
    it, while the funder's payment is still out there.
    """
    return database.query_all(
        "SELECT r.id AS refund_id, i.number AS number, f.reference AS funder, "
        "r.amount_cents AS amount, r.refunded_on AS refunded_on, MIN(p.received_on) AS first_paid "
        "FROM invoice_refunds r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "JOIN payments p ON p.invoice_id = r.invoice_id "
        "WHERE r.refunded_on BETWEEN ? AND ? "
        "GROUP BY r.id HAVING r.refunded_on < MIN(p.received_on) "
        "ORDER BY r.refunded_on, i.number",
        (store_day(start), store_day(end)),
    )


def on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every refund in a window against an invoice that has been voided.

    A void invoice is one the agency withdrew: nothing is owed on it, so nothing is returned against
    it either. A refund on one sends money out for a bill that no longer exists, and the cash report
    counts it as a return of money that was never owed.
    """
    return database.query_all(
        "SELECT r.id AS refund_id, i.number AS number, f.reference AS funder, "
        "r.amount_cents AS amount, r.refunded_on AS refunded_on, r.reason AS reason "
        "FROM invoice_refunds r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.refunded_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY r.refunded_on, i.number",
        (store_day(start), store_day(end)),
    )


def refunded_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every refund in a window that went back before its invoice was issued.

    A refund returns money the funder paid on an invoice they have. One dated before the invoice
    went out returns money against a bill nobody has seen, and the cash report counts a return of
    money that was never owed.
    """
    return database.query_all(
        "SELECT r.id AS refund_id, i.number AS number, f.reference AS funder, "
        "r.amount_cents AS amount, r.refunded_on AS refunded_on, i.issued_on AS issued_on "
        "FROM invoice_refunds r JOIN invoices i ON i.id = r.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE r.refunded_on BETWEEN ? AND ? AND i.issued_on IS NOT NULL "
        "AND r.refunded_on < i.issued_on "
        "ORDER BY r.refunded_on, i.number",
        (store_day(start), store_day(end)),
    )
