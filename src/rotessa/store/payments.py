"""Payments recorded against an invoice.

They were part of the invoice repository until it reached the size this
repository allows a file to reach; a payment is a row about money arriving, which
is a different thing from the claim it answers.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import PaymentMethod
from rotessa.store import coerce, ledger
from rotessa.store.database import Database
from rotessa.store.records import Payment
from rotessa.store.refunds import NET_RECEIPTS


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
    """Settling payments in the window. Later refunds cannot erase a settlement."""
    return ledger.movements(
        database,
        end=end,
        select="""
        , daily AS (
            SELECT invoice_id, number, funder, issued_on, due_on, day_on,
                   sum(amount) AS change, max(kind = 'payment') AS received
            FROM movements GROUP BY invoice_id, day_on
        ), running AS (
            SELECT *, sum(change) OVER (
                PARTITION BY invoice_id ORDER BY day_on
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) AS balance FROM daily
        )
        SELECT number, funder, issued_on, due_on, day_on AS paid_on
        FROM running LEFT JOIN carried USING(invoice_id)
        WHERE received AND balance = coalesce(reduction, 0) AND day_on >= ?
        ORDER BY funder, day_on, number
        """,
        parameters=(start.isoformat(),),
    )


def received_between(database: Database, *, start: date, end: date) -> list[Row]:
    return ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT day_on, -sum(amount) AS amount FROM movements WHERE kind = 'payment'
        GROUP BY day_on ORDER BY day_on
    """,
    )


def by_method_between(database: Database, *, start: date, end: date) -> list[Row]:
    return ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT method, count(*) AS payments, -sum(amount) AS amount FROM movements
        WHERE kind = 'payment' GROUP BY method ORDER BY amount DESC
    """,
    )


def received_by_funder(database: Database, *, start: date, end: date) -> list[Row]:
    return ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT funder, count(*) AS payments, -sum(amount) AS amount FROM movements
        WHERE kind = 'payment' GROUP BY funder ORDER BY amount DESC, funder
    """,
    )


def received_by_funder_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, str, int]]:
    """Money received in a window, as (month, funder reference, amount), biggest first.

    The funder is read through the invoice the payment settled, which is the only place the
    two are joined: a payment names an invoice, not a contract.
    """
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT month, funder, -sum(amount) AS amount FROM movements WHERE kind = 'payment'
        GROUP BY month, funder ORDER BY month, amount DESC, funder
    """,
    )
    received: list[tuple[date, str, int]] = []
    for row in rows:
        year, number = str(row["month"]).split("-")
        received.append(
            (date(int(year), int(number), 1), str(row["funder"]), int(str(row["amount"])))
        )
    return received


def _collection(database: Database, start: date, end: date, *, by_month: bool) -> list[Row]:
    group = "month" if by_month else "funder"
    return ledger.movements(
        database,
        start=start,
        end=end,
        select=f"""
        SELECT {group}, sum(kind = 'invoice') AS invoices, sum(billed) AS invoiced,
               sum(CASE WHEN kind IN ('payment','refund') THEN -amount ELSE 0 END) AS collected
        FROM movements WHERE kind IN ('invoice','void','credit','payment','refund')
        GROUP BY {group} ORDER BY {group}
    """,
    )


def collected_against_issued(database: Database, *, start: date, end: date) -> list[Row]:
    return _collection(database, start, end, by_month=False)


def collected_by_issue_month(database: Database, *, start: date, end: date) -> list[Row]:
    return _collection(database, start, end, by_month=True)


def settled_with_due(database: Database, *, start: date, end: date) -> list[Row]:
    return [row for row in settled_between(database, start=start, end=end) if row["due_on"]]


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
    """Report unmatched receipts except late entries already applied to a replacement."""
    return database.query_all(
        "SELECT p.id AS payment_id, i.number AS invoice, f.reference AS funder, "
        "p.received_on AS received_on, p.amount_cents AS amount, p.method AS method "
        "FROM payments p JOIN invoices i ON i.id = p.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        f"JOIN {NET_RECEIPTS} cash ON cash.invoice_id = i.id AND cash.held <> 0 "
        "WHERE p.received_on BETWEEN ? AND ? AND i.state = 'void' "
        # A bank receipt entered after withdrawal for an earlier day reduces
        # the replacement directly. It was never held when the bill was voided.
        "AND NOT EXISTS (SELECT 1 FROM invoices replacement "
        "JOIN audit_log a ON a.entity_id = i.id AND a.action = 'invoice.void' "
        "WHERE p.received_on < i.voided_on AND p.created_at >= a.ts "
        "AND replacement.funder_id = i.funder_id AND replacement.id <> i.id "
        "AND replacement.period_start = i.period_start AND replacement.period_end = i.period_end "
        "AND replacement.issued_on >= i.voided_on AND replacement.state <> 'void') "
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
