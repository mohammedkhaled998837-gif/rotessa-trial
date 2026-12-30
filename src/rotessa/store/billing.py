"""Invoices, their lines, payments, and the pay lines owed to carers.

Paid money is never stored twice: what a funder has paid is the sum of that
invoice's payments, read in the query that needs it. One source of truth means
a payment cannot be recorded and then forgotten.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from sqlite3 import Row

from rotessa.errors import NotFoundError
from rotessa.specs.enums import InvoiceState
from rotessa.store import coerce
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from rotessa.store.rows import RowLike
from rotessa.store.sql import (
    assign_clause,
    checked_columns,
    filters,
    insert_row,
    json_array,
    limit_clause,
    limit_parameters,
    records,
)

_INVOICE_UPDATABLE = frozenset({"state", "issued_on", "due_on", "credited_cents", "updated_at"})

_INVOICE_COLUMNS = (
    "id, number, funder_id, period_start, period_end, state, issued_on, due_on, "
    "minutes_billed, subtotal_cents, tax_cents, total_cents, credited_cents, "
    "retained_cents, created_at, updated_at"
)

#: The invoice columns, for the report module that reads the same table.
INVOICE_COLUMNS = _INVOICE_COLUMNS
_LINE_COLUMNS = (
    "id, invoice_id, position, client_reference, description, visits, minutes, rate_cents, "
    "amount_cents, funded"
)


def to_record(row: RowLike) -> Invoice:
    return Invoice(
        id=str(row["id"]),
        number=str(row["number"]),
        funder_id=str(row["funder_id"]),
        period_start=coerce.day(str(row["period_start"]), column="invoices.period_start"),
        period_end=coerce.day(str(row["period_end"]), column="invoices.period_end"),
        state=InvoiceState.parse(str(row["state"]), field="invoice.state"),
        issued_on=coerce.maybe_day(
            coerce.opt_str(row, "issued_on"),
            column="invoices.issued_on",
        ),
        due_on=coerce.maybe_day(coerce.opt_str(row, "due_on"), column="invoices.due_on"),
        minutes_billed=int(str(row["minutes_billed"])),
        subtotal_cents=int(str(row["subtotal_cents"])),
        tax_cents=int(str(row["tax_cents"])),
        total_cents=int(str(row["total_cents"])),
        credited_cents=int(str(row["credited_cents"])),
        retained_cents=int(str(row["retained_cents"])),
        created_at=coerce.instant(str(row["created_at"]), column="invoices.created_at"),
        updated_at=coerce.instant(str(row["updated_at"]), column="invoices.updated_at"),
    )


def line_to_record(row: RowLike) -> InvoiceLine:
    return InvoiceLine(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        position=int(str(row["position"])),
        client_reference=str(row["client_reference"]),
        description=str(row["description"]),
        visits=int(str(row["visits"])),
        minutes=int(str(row["minutes"])),
        rate_cents=int(str(row["rate_cents"])),
        amount_cents=int(str(row["amount_cents"])),
        funded=coerce.flag(row["funded"], column="invoice_lines.funded"),
    )


def insert_invoice(database: Database, invoice: Invoice) -> None:
    insert_row(
        database,
        "invoices",
        _INVOICE_COLUMNS,
        (
            invoice.id,
            invoice.number,
            invoice.funder_id,
            invoice.period_start.isoformat(),
            invoice.period_end.isoformat(),
            str(invoice.state),
            coerce.store_day(invoice.issued_on),
            coerce.store_day(invoice.due_on),
            invoice.minutes_billed,
            invoice.subtotal_cents,
            invoice.tax_cents,
            invoice.total_cents,
            invoice.credited_cents,
            invoice.retained_cents,
            coerce.store_instant(invoice.created_at),
            coerce.store_instant(invoice.updated_at),
        ),
    )


def get_invoice(database: Database, invoice_id: str) -> Invoice:
    row = database.query_one(f"SELECT {_INVOICE_COLUMNS} FROM invoices WHERE id = ?", (invoice_id,))
    if row is None:
        raise NotFoundError("no such invoice", context={"invoice_id": invoice_id})
    return to_record(row)


def find_invoice(database: Database, number: str) -> Invoice | None:
    row = database.query_one(
        f"SELECT {_INVOICE_COLUMNS} FROM invoices WHERE number = ?", (number.strip(),)
    )
    return None if row is None else to_record(row)


def find_period_invoice(
    database: Database, *, funder_id: str, period_start: date, period_end: date
) -> Invoice | None:
    row = database.query_one(
        f"SELECT {_INVOICE_COLUMNS} FROM invoices WHERE funder_id = ? AND period_start = ? "
        "AND period_end = ? AND state <> 'void'",
        (funder_id, period_start.isoformat(), period_end.isoformat()),
    )
    return None if row is None else to_record(row)


def update_invoice(database: Database, invoice_id: str, changes: Mapping[str, object]) -> None:
    columns = checked_columns(changes, _INVOICE_UPDATABLE)
    values = [changes[column] for column in columns]
    database.execute(
        f"UPDATE invoices SET {assign_clause(columns)} WHERE id = ?", (*values, invoice_id)
    )


def add_line(database: Database, line: InvoiceLine) -> None:
    insert_row(
        database,
        "invoice_lines",
        _LINE_COLUMNS,
        (
            line.id,
            line.invoice_id,
            line.position,
            line.client_reference,
            line.description,
            line.visits,
            line.minutes,
            line.rate_cents,
            line.amount_cents,
            1 if line.funded else 0,
        ),
    )


def lines_for(database: Database, invoice_id: str) -> list[InvoiceLine]:
    rows = database.query_all(
        f"SELECT {_LINE_COLUMNS} FROM invoice_lines WHERE invoice_id = ? ORDER BY position",
        (invoice_id,),
    )
    return [line_to_record(row) for row in rows]


def list_invoices(
    database: Database,
    *,
    funder_id: str | None = None,
    states: Sequence[InvoiceState] | None = None,
    limit: int | None = None,
) -> list[Invoice]:
    clauses, parameters = filters(limit)
    if funder_id is not None:
        clauses.append("funder_id = ?")
        parameters.append(funder_id)
    if states is not None:
        clauses.append("state IN (SELECT value FROM json_each(?))")
        parameters.append(json_array(str(state) for state in states))
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    parameters.extend(limit_parameters(limit))
    rows = database.query_all(
        f"SELECT {_INVOICE_COLUMNS} FROM invoices{where} ORDER BY number DESC{limit_clause(limit)}",
        tuple(parameters),
    )
    return records(rows, to_record)


#: What an invoice still owes, written once.
#:
#: Every report that says "due" asks the same question, and a second copy of this
#: expression is how an ageing report and a dashboard end up disagreeing about
#: the same invoice. It is aliased to ``i`` (invoices) and ``p`` (the payment
#: total joined beside it), and it never goes below zero: an invoice that was
#: over-credited is a credit to refund, not a negative debt.
#: What the invoice claims once credits, open disputes and write-offs are taken
#: off. One definition, because the due figure and the overpaid figure are the
#: same arithmetic with the payment total on opposite sides of it.
NET_CLAIM_EXPRESSION = (
    "(i.total_cents - i.credited_cents - coalesce(d.disputed, 0) - coalesce(w.written_off, 0))"
)

#: What a funder has actually left with the agency: payments received less refunds
#: sent back. A refund returns money, so the invoice owes it again.
PAID_NET_EXPRESSION = "coalesce(p.paid, 0) - coalesce(r.refunded, 0)"

DUE_EXPRESSION = f"max(0, {NET_CLAIM_EXPRESSION} - ({PAID_NET_EXPRESSION}))"

#: The payment total every due query joins beside the invoice.
PAID_SUBQUERY = "(SELECT invoice_id, sum(amount_cents) AS paid FROM payments GROUP BY invoice_id)"

#: Money sent back on an invoice, joined beside the payment total.
REFUNDED_SUBQUERY = (
    "(SELECT invoice_id, sum(amount_cents) AS refunded FROM invoice_refunds GROUP BY invoice_id)"
)

#: The money the agency decided not to collect. It comes off the due figure
#: rather than the invoice's own total, because the claim was right and the
#: decision not to pursue it is a later, separate act.
WRITTEN_OFF_SUBQUERY = (
    "(SELECT invoice_id, sum(amount_cents) AS written_off FROM invoice_write_offs "
    "GROUP BY invoice_id)"
)

#: The money a funder is holding back while they query it, joined beside the
#: invoice. Only an open dispute counts: a settled one has either become a credit
#: note, which the invoice already carries, or gone back to being owed.
DISPUTED_SUBQUERY = (
    "(SELECT invoice_id, sum(amount_cents) AS disputed FROM invoice_disputes "
    "WHERE resolved_on IS NULL GROUP BY invoice_id)"
)

#: The invoice states that can still owe money. A draft has not been asked for
#: and a void has been withdrawn, so neither belongs in a figure called due.
OWING_STATES = ("issued", "part_paid")


def paid_total(database: Database, invoice_id: str) -> int:
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM payments WHERE invoice_id = ?",
        (invoice_id,),
    )


def open_disputed(database: Database, invoice_id: str) -> int:
    """How much of this invoice a funder is holding back while they query it."""
    return database.scalar_int(
        "SELECT coalesce(sum(amount_cents), 0) FROM invoice_disputes "
        "WHERE invoice_id = ? AND resolved_on IS NULL",
        (invoice_id,),
    )


def outstanding(database: Database, invoice_id: str) -> int:
    row = database.query_one(
        f"SELECT i.state AS state, {DUE_EXPRESSION} AS due FROM invoices i "
        f"LEFT JOIN {PAID_SUBQUERY} p ON p.invoice_id = i.id "
        f"LEFT JOIN {DISPUTED_SUBQUERY} d ON d.invoice_id = i.id "
        f"LEFT JOIN {WRITTEN_OFF_SUBQUERY} w ON w.invoice_id = i.id "
        f"LEFT JOIN {REFUNDED_SUBQUERY} r ON r.invoice_id = i.id WHERE i.id = ?",
        (invoice_id,),
    )
    if row is None:
        raise NotFoundError("no such invoice", context={"invoice_id": invoice_id})
    # A draft was never asked for and a void was withdrawn, so neither owes
    # anything however the columns add up. This is the one place that decides it.
    if str(row["state"]) not in OWING_STATES:
        return 0
    return int(str(row["due"]))


def total_outstanding(database: Database) -> int:
    """What every invoice that can still owe money adds up to, in cents."""
    placeholders = ", ".join("?" * len(OWING_STATES))
    return database.scalar_int(
        f"SELECT coalesce(sum({DUE_EXPRESSION}), 0) FROM invoices i "
        f"LEFT JOIN {PAID_SUBQUERY} p ON p.invoice_id = i.id "
        f"LEFT JOIN {DISPUTED_SUBQUERY} d ON d.invoice_id = i.id "
        f"LEFT JOIN {WRITTEN_OFF_SUBQUERY} w ON w.invoice_id = i.id "
        f"LEFT JOIN {REFUNDED_SUBQUERY} r ON r.invoice_id = i.id "
        f"WHERE i.state IN ({placeholders})",
        OWING_STATES,
    )


@dataclass(frozen=True, slots=True)
class OutstandingInvoice:
    """One unpaid invoice, as the ageing report needs it."""

    number: str
    funder_reference: str
    due_on: date
    due_cents: int


def ageing(database: Database, *, as_of: date) -> list[OutstandingInvoice]:
    rows = database.query_all(
        f"SELECT i.number AS number, f.reference AS funder, i.due_on AS due_on, "
        f"       {DUE_EXPRESSION} AS due "
        "FROM invoices i "
        "JOIN funders f ON f.id = i.funder_id "
        f"LEFT JOIN {PAID_SUBQUERY} p ON p.invoice_id = i.id "
        f"LEFT JOIN {DISPUTED_SUBQUERY} d ON d.invoice_id = i.id "
        f"LEFT JOIN {WRITTEN_OFF_SUBQUERY} w ON w.invoice_id = i.id "
        f"LEFT JOIN {REFUNDED_SUBQUERY} r ON r.invoice_id = i.id "
        f"WHERE i.state IN ({', '.join('?' * len(OWING_STATES))}) AND i.due_on <= ? "
        f"  AND {DUE_EXPRESSION} > 0 "
        "ORDER BY i.due_on",
        (*OWING_STATES, as_of.isoformat()),
    )
    return [
        OutstandingInvoice(
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            due_on=coerce.day(str(row["due_on"]), column="invoices.due_on"),
            due_cents=int(str(row["due"])),
        )
        for row in rows
    ]


def owed_invoices(database: Database, *, funder_id: str | None = None) -> list[OutstandingInvoice]:
    """Every invoice that still owes money, oldest due date first.

    ``ageing`` answers a different question: what is late. Money can arrive before
    a due date, and a payment applied by due date must see an invoice that is not
    late yet, or a funder paying early is told there is nothing to pay.
    """
    clauses = [f"i.state IN ({', '.join('?' * len(OWING_STATES))})", f"{DUE_EXPRESSION} > 0"]
    parameters: list[object] = list(OWING_STATES)
    if funder_id is not None:
        clauses.append("i.funder_id = ?")
        parameters.append(funder_id)
    rows = database.query_all(
        f"SELECT i.number AS number, f.reference AS funder, i.due_on AS due_on, "
        f"       {DUE_EXPRESSION} AS due "
        "FROM invoices i "
        "JOIN funders f ON f.id = i.funder_id "
        f"LEFT JOIN {PAID_SUBQUERY} p ON p.invoice_id = i.id "
        f"LEFT JOIN {DISPUTED_SUBQUERY} d ON d.invoice_id = i.id "
        f"LEFT JOIN {WRITTEN_OFF_SUBQUERY} w ON w.invoice_id = i.id "
        f"LEFT JOIN {REFUNDED_SUBQUERY} r ON r.invoice_id = i.id "
        f"WHERE {' AND '.join(clauses)} "
        "ORDER BY i.due_on, i.number",
        tuple(parameters),
    )
    return [
        OutstandingInvoice(
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            due_on=coerce.day(str(row["due_on"]), column="invoices.due_on"),
            due_cents=int(str(row["due"])),
        )
        for row in rows
    ]


def billed_by_funder(database: Database, *, start: date, end: date) -> list[tuple[str, int]]:
    """What each funder was billed for the invoices issued in a window, biggest first.

    The window is the invoices' own issue dates, so the figure is what a period asked
    for rather than what a period's care came to. Void invoices are left out: they were
    never asked for.
    """
    rows = database.query_all(
        "SELECT f.reference AS funder, SUM(i.total_cents) AS billed "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state != ? AND i.issued_on IS NOT NULL "
        "  AND i.issued_on >= ? AND i.issued_on <= ? "
        "GROUP BY f.reference ORDER BY billed DESC, f.reference",
        (str(InvoiceState.VOID), start.isoformat(), end.isoformat()),
    )
    return [(str(row["funder"]), int(str(row["billed"]))) for row in rows]


def billed_by_funder_month(
    database: Database, *, start: date, end: date
) -> list[tuple[str, str, int]]:
    """The same figure a month at a time, as (month, funder, billed).

    A month is the bucket a board reads, so the same sum is offered in it: the question
    of whether one contract has grown to carry the agency is asked month by month.
    """
    rows = database.query_all(
        "SELECT substr(i.issued_on, 1, 7) AS month, f.reference AS funder, "
        "       SUM(i.total_cents) AS billed "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state != ? AND i.issued_on IS NOT NULL "
        "  AND i.issued_on >= ? AND i.issued_on <= ? "
        "GROUP BY month, f.reference ORDER BY month, billed DESC, f.reference",
        (str(InvoiceState.VOID), start.isoformat(), end.isoformat()),
    )
    return [(str(row["month"]), str(row["funder"]), int(str(row["billed"]))) for row in rows]


def duplicated_periods(database: Database) -> list[Row]:
    """Every funder-and-period that more than one live invoice claims.

    A period should be billed once. Two live invoices for the same fortnight are either a
    re-issue that never voided the first or a run that was made twice, and both of them ask
    the funder for the same money.
    """
    return database.query_all(
        "SELECT f.reference AS funder, i.period_start AS period_start, "
        "i.period_end AS period_end, count(*) AS invoices, "
        "group_concat(i.number, ' ') AS numbers, sum(i.total_cents) AS claimed "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state <> 'void' "
        "GROUP BY i.funder_id, i.period_start, i.period_end HAVING count(*) > 1 "
        "ORDER BY f.reference, i.period_start",
    )


def lines_for_unknown_clients(database: Database) -> list[Row]:
    """Every invoice line whose client reference no client record answers to.

    The line carries the reference as text, not as a link. A line written with a reference nobody
    owns is money claimed for a client the office cannot find: the funder queries it, and the visit
    it is meant to cover is never matched to anybody's record.
    """
    return database.query_all(
        "SELECT i.number AS number, f.reference AS funder, l.client_reference AS client, "
        "l.description AS description, l.amount_cents AS amount_cents, i.state AS state "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE NOT EXISTS (SELECT 1 FROM clients c WHERE c.reference = l.client_reference) "
        "ORDER BY i.number, l.position",
    )


def overlapping_periods(database: Database) -> list[Row]:
    """Every pair of live invoices for one funder whose billing periods overlap.

    Two invoices for the same fortnight are caught by the duplicate report. Two invoices whose
    periods only overlap - a fortnight billed inside a month - are the same money claimed twice with
    different boundaries, and neither invoice looks wrong on its own.
    """
    return database.query_all(
        "SELECT f.reference AS funder, a.number AS first_number, b.number AS second_number, "
        "a.period_start AS first_start, a.period_end AS first_end, "
        "b.period_start AS second_start, b.period_end AS second_end, "
        "a.total_cents + b.total_cents AS claimed "
        "FROM invoices a JOIN invoices b ON b.funder_id = a.funder_id AND b.id > a.id "
        "JOIN funders f ON f.id = a.funder_id "
        "WHERE a.state <> 'void' AND b.state <> 'void' "
        "AND a.period_start <= b.period_end AND b.period_start <= a.period_end "
        "ORDER BY f.reference, a.period_start, b.period_start",
    )


def issued_before_the_period_closed(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice issued in a window before its own billing period ended.

    An invoice is the claim for a period that has been worked. Issuing it before the period ends
    bills days that have not happened yet: the visits behind them are still moving, the minutes are
    a guess, and the funder is asked for a number the agency will have to credit back.
    """
    return database.query_all(
        "SELECT i.number AS number, f.reference AS funder, i.issued_on AS issued_on, "
        "i.period_end AS period_end, i.total_cents AS amount, i.state AS state "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state <> 'void' AND i.issued_on IS NOT NULL "
        "AND i.issued_on BETWEEN ? AND ? AND i.issued_on < i.period_end "
        "ORDER BY i.issued_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def due_before_issued(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice issued in a window that falls due before it was issued.

    The due date is the issue date plus the funder's terms, so it can never come first. An invoice
    that falls due before it went out was keyed by hand or issued against terms that changed
    afterwards: the ageing report puts it straight into arrears, and the chase goes out the day the
    invoice does.
    """
    return database.query_all(
        "SELECT i.number AS number, f.reference AS funder, i.issued_on AS issued_on, "
        "i.due_on AS due_on, i.total_cents AS amount, i.state AS state "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state <> 'void' AND i.issued_on IS NOT NULL AND i.due_on IS NOT NULL "
        "AND i.issued_on BETWEEN ? AND ? AND i.due_on < i.issued_on "
        "ORDER BY i.issued_on, i.number",
        (coerce.store_day(start), coerce.store_day(end)),
    )
