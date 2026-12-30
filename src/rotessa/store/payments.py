"""Payments recorded against an invoice.

They were part of the invoice repository until it reached the size this
repository allows a file to reach; a payment is a row about money arriving, which
is a different thing from the claim it answers.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import PaymentMethod
from rotessa.store import coerce
from rotessa.store.database import Database
from rotessa.store.records import Payment


def record_payment(database: Database, payment: Payment) -> None:
    database.execute(
        "INSERT INTO payments "
        "(id, invoice_id, amount_cents, received_on, method, reference, actor, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            payment.id,
            payment.invoice_id,
            payment.amount_cents,
            payment.received_on.isoformat(),
            str(payment.method),
            coerce.text_or_none(payment.reference),
            payment.actor,
            coerce.store_instant(payment.created_at),
        ),
    )


def payments_for(database: Database, invoice_id: str) -> list[Payment]:
    rows = database.query_all(
        "SELECT * FROM payments WHERE invoice_id = ? ORDER BY received_on, id", (invoice_id,)
    )
    return [
        Payment(
            id=str(row["id"]),
            invoice_id=str(row["invoice_id"]),
            amount_cents=int(str(row["amount_cents"])),
            received_on=coerce.day(str(row["received_on"]), column="payments.received_on"),
            method=PaymentMethod.parse(str(row["method"]), field="payments.method"),
            reference=coerce.opt_str(row, "reference"),
            actor=str(row["actor"]),
            created_at=coerce.instant(str(row["created_at"]), column="payments.created_at"),
        )
        for row in rows
    ]


def settled_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice issued in a window that has since been paid off.

    One row per invoice with the day the last payment arrived, which is what a
    days-to-pay measure needs: the invoice's own dates say when the money was
    asked for, and only the payments say when it came.
    """
    return database.query_all(
        "SELECT i.number AS number, f.reference AS funder, i.issued_on AS issued_on, "
        "       max(p.received_on) AS paid_on, i.total_cents AS total_cents "
        "FROM invoices i "
        "JOIN funders f ON f.id = i.funder_id "
        "JOIN payments p ON p.invoice_id = i.id "
        "WHERE i.state = 'paid' AND i.issued_on BETWEEN ? AND ? "
        "GROUP BY i.id "
        "ORDER BY f.reference, i.issued_on",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def received_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Payments received in a window, which is what a cash view adds up."""
    return database.query_all(
        "SELECT received_on AS day_on, sum(amount_cents) AS amount FROM payments "
        "WHERE received_on BETWEEN ? AND ? GROUP BY received_on ORDER BY received_on",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def by_method_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Payments received in a window, counted and added up by how they were paid."""
    return database.query_all(
        "SELECT method AS method, count(*) AS payments, sum(amount_cents) AS amount "
        "FROM payments WHERE received_on BETWEEN ? AND ? "
        "GROUP BY method ORDER BY sum(amount_cents) DESC",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def received_by_funder(database: Database, *, start: date, end: date) -> list[Row]:
    """Payments received in a window, added up per funder.

    The cash view adds the same rows up by day; this is the same money asked a
    different way, and it joins the invoice only to find the funder it came from.
    """
    return database.query_all(
        "SELECT f.reference AS funder, count(*) AS payments, sum(p.amount_cents) AS amount "
        "FROM payments p "
        "JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? "
        "GROUP BY f.reference ORDER BY sum(p.amount_cents) DESC, f.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def received_by_funder_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, str, int]]:
    """Money received in a window, as (month, funder reference, amount), biggest first.

    The funder is read through the invoice the payment settled, which is the only place the
    two are joined: a payment names an invoice, not a contract.
    """
    rows = database.query_all(
        "SELECT substr(p.received_on, 1, 7) AS month, f.reference AS funder, "
        "       coalesce(sum(p.amount_cents), 0) AS amount "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? "
        "GROUP BY month, f.reference ORDER BY month, amount DESC, f.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )
    received: list[tuple[date, str, int]] = []
    for row in rows:
        year, number = str(row["month"]).split("-")
        received.append(
            (date(int(year), int(number), 1), str(row["funder"]), int(str(row["amount"])))
        )
    return received


def collected_against_issued(database: Database, *, start: date, end: date) -> list[Row]:
    """What was invoiced in a window per funder, and what has since been paid on it.

    The window is the invoices' own issue dates, and the payments are counted
    whenever they arrived: a collection rate asks how much of a month's billing has
    been collected, not how much arrived inside that month.
    """
    return database.query_all(
        "SELECT f.reference AS funder, "
        "       count(DISTINCT i.id) AS invoices, "
        "       coalesce(sum(i.total_cents), 0) AS invoiced, "
        "       coalesce(sum((SELECT sum(p.amount_cents) FROM payments p "
        "                     WHERE p.invoice_id = i.id)), 0) AS collected "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state != 'void' AND i.issued_on BETWEEN ? AND ? "
        "GROUP BY f.reference ORDER BY f.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def collected_by_issue_month(database: Database, *, start: date, end: date) -> list[Row]:
    """Billing and what has been paid against it, grouped by the month of issue."""
    return database.query_all(
        "SELECT substr(i.issued_on, 1, 7) AS month, "
        "       count(DISTINCT i.id) AS invoices, "
        "       coalesce(sum(i.total_cents), 0) AS invoiced, "
        "       coalesce(sum((SELECT sum(p.amount_cents) FROM payments p "
        "                     WHERE p.invoice_id = i.id)), 0) AS collected "
        "FROM invoices i "
        "WHERE i.state != 'void' AND i.issued_on BETWEEN ? AND ? "
        "GROUP BY month ORDER BY month",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def settled_with_due(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice issued in a window that has been paid off, with the day it was due.

    ``settled_between`` answers how long the money took; this answers whether it was
    early, on time or late against the terms the invoice was issued on.
    """
    return database.query_all(
        "SELECT f.reference AS funder, i.due_on AS due_on, max(p.received_on) AS paid_on "
        "FROM invoices i "
        "JOIN funders f ON f.id = i.funder_id "
        "JOIN payments p ON p.invoice_id = i.id "
        "WHERE i.state = 'paid' AND i.issued_on BETWEEN ? AND ? AND i.due_on IS NOT NULL "
        "GROUP BY i.id ORDER BY f.reference, i.issued_on",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def unreferenced_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Every payment received in a window that carries no reference, with its invoice.

    A reference is what ties a payment to the remittance the funder sent. Without one the
    money is in the bank and nobody can say which invoice it was for.
    """
    return database.query_all(
        "SELECT p.id AS payment_id, p.received_on AS received_on, p.amount_cents AS amount, "
        "p.method AS method, i.number AS invoice, f.reference AS funder "
        "FROM payments p "
        "JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? "
        "AND (p.reference IS NULL OR trim(p.reference) = '') "
        "ORDER BY p.received_on, f.reference, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def repeated_payments(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice that took the same amount more than once on the same day.

    Two payments of the same amount on the same day against one invoice are either two transfers
    that really happened or the same one keyed twice. The bank statement is the only thing that
    can tell them apart, and by the time anybody looks the funder has been credited twice.
    """
    return database.query_all(
        "SELECT i.number AS invoice, f.reference AS funder, p.received_on AS received_on, "
        "p.amount_cents AS amount, count(*) AS payments, group_concat(p.id, ' ') AS ids "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? "
        "GROUP BY p.invoice_id, p.received_on, p.amount_cents HAVING count(*) > 1 "
        "ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def taken_on_void_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every payment received in a window against an invoice that was voided.

    A void invoice was withdrawn: the claim never stood. Money taken against one is money the
    funder paid for something the agency says it never billed, and it has to go back or be
    re-applied to the invoice that replaced it.
    """
    return database.query_all(
        "SELECT p.id AS payment_id, i.number AS invoice, f.reference AS funder, "
        "p.received_on AS received_on, p.amount_cents AS amount, p.method AS method "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? AND i.state = 'void' "
        "ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def taken_before_issue(database: Database, *, start: date, end: date) -> list[Row]:
    """Every payment received in a window before the invoice it is against was issued.

    Money keyed against an invoice that did not exist yet is either a payment put on the wrong
    invoice or an issue date recorded later than the invoice went out. Either way the cash arrives
    before the claim, and the ageing report has nothing to age it against.
    """
    return database.query_all(
        "SELECT p.id AS payment_id, i.number AS number, f.reference AS funder, "
        "p.received_on AS received_on, i.issued_on AS issued_on, p.amount_cents AS amount "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? AND i.issued_on IS NOT NULL "
        "AND p.received_on < i.issued_on "
        "ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def over_the_invoice_total(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice that took more money than it asks for in a window of receipt days.

    An invoice asks for a total and the payments settle it. Money received past that total is money
    the funder does not owe: a payment keyed against the wrong invoice, a duplicate receipt, or a
    settlement of the following month's invoice entered on this one.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.total_cents AS total, SUM(p.amount_cents) AS received "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? AND i.state <> 'void' "
        "GROUP BY i.id HAVING SUM(p.amount_cents) > i.total_cents "
        "ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def taken_on_draft_invoices(database: Database, *, start: date, end: date) -> list[Row]:
    """Every payment received in a window against an invoice that was still a draft.

    A draft is an invoice the agency has not sent: the figures can still change, and the funder has
    never seen it. Money received against one is money the funder paid for a bill they were not
    given, and the receipt disappears from the ledger the moment the draft is rebuilt.
    """
    return database.query_all(
        "SELECT p.id AS payment_id, i.id AS invoice_id, i.number AS number, "
        "f.reference AS funder, p.amount_cents AS amount, p.received_on AS received_on "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? AND i.state = 'draft' "
        "ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def taken_before_the_period_started(database: Database, *, start: date, end: date) -> list[Row]:
    """Every payment in a window received before the period it settles had begun.

    An invoice bills a period of care and is settled after that care was delivered. Money received
    before the period began settles a bill for work that had not been done: either the period on the
    invoice is wrong or the receipt belongs to a different invoice.
    """
    return database.query_all(
        "SELECT p.id AS payment_id, i.number AS number, f.reference AS funder, "
        "p.amount_cents AS amount, p.received_on AS received_on, "
        "i.period_start AS period_start "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE p.received_on BETWEEN ? AND ? AND p.received_on < i.period_start "
        "ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def taken_after_the_balance_was_written_off(
    database: Database, *, start: date, end: date
) -> list[Row]:
    """Every payment in a window received after the invoice's balance had been given up on.

    A write-off says the agency will not collect the rest. Money that arrives afterwards is money
    the books already treated as lost: either the write-off was premature or the receipt is keyed
    against the wrong invoice, and the loss stays while the cash lands in another month.
    """
    return database.query_all(
        "SELECT p.id AS payment_id, i.number AS number, f.reference AS funder, "
        "p.amount_cents AS amount, p.received_on AS received_on, "
        "MIN(w.written_off_on) AS written_off_on "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "JOIN invoice_write_offs w ON w.invoice_id = i.id "
        "WHERE p.received_on BETWEEN ? AND ? AND p.received_on > w.written_off_on "
        "GROUP BY p.id ORDER BY p.received_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def duplicate_payment(
    database: Database,
    *,
    invoice_id: str,
    amount_cents: int,
    received_on: date,
    reference: str | None,
) -> Payment | None:
    """The payment already booked for the same money on the same day, if there is one.

    A bank line keyed twice is the same transfer, not a second one. The reference is part of the
    match, so two identical amounts on one day with different references stay two payments.
    """
    wanted = (reference or "").strip()
    for payment in payments_for(database, invoice_id):
        if (
            payment.amount_cents == amount_cents
            and payment.received_on == received_on
            and (payment.reference or "").strip() == wanted
        ):
            return payment
    return None
