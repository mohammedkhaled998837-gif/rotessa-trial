"""The debt ledger: every movement that changes what a funder owes, by month.

The other money stores answer one question each - what was invoiced, what arrived,
what went back. A reconciliation needs the movements in one place, grouped the way
a statement groups them, because a balance that cannot be rolled forward from one
month to the next is a balance nobody can check.

Five things move a debt: an invoice is issued, a credit note reduces the claim, a
payment arrives, a refund goes back, and a balance is written off. A dispute is not
one of them: it holds money without changing the debt, so it stays out of the ledger
and is reported where the arguments are.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.coerce import store_day
from rotessa.store.database import Database

#: The five movements, in the order the ledger reports them.
MOVEMENT_ORDER = ("invoiced", "credited", "received", "refunded", "written_off")

#: Each movement: the table it comes from, the day it happened, the amount it moves,
#: and the condition that keeps a withdrawn invoice out of the ledger.
_MOVEMENTS = (
    ("invoices", "i.issued_on", "i.total_cents", "invoiced", "i.state != 'void'"),
    ("credit_notes", "t.issued_on", "t.amount_cents", "credited", "1 = 1"),
    ("payments", "t.received_on", "t.amount_cents", "received", "1 = 1"),
    ("invoice_refunds", "t.refunded_on", "t.amount_cents", "refunded", "1 = 1"),
    ("invoice_write_offs", "t.written_off_on", "t.amount_cents", "written_off", "1 = 1"),
)


def _source(table: str) -> str:
    """The join every movement shares, so a funder filter means the same in each."""
    if table == "invoices":
        return "FROM invoices i JOIN funders f ON f.id = i.funder_id"
    return (
        f"FROM {table} t JOIN invoices i ON i.id = t.invoice_id "
        "JOIN funders f ON f.id = i.funder_id"
    )


def _movement_union(
    *, start: date, end: date, funder_reference: str | None, inclusive: bool = True
) -> tuple[str, list[object]]:
    """One branch per movement, each summing into its own column of a five-wide row."""
    parts: list[str] = []
    parameters: list[object] = []
    for table, column, amount, name, condition in _MOVEMENTS:
        columns = [f"substr({column}, 1, 7) AS month", "f.reference AS funder"] + [
            f"coalesce(sum({amount}), 0) AS {movement}" if movement == name else f"0 AS {movement}"
            for movement in MOVEMENT_ORDER
        ]
        branch = f"SELECT {', '.join(columns)} {_source(table)} WHERE {condition} AND {column} " + (
            "BETWEEN ? AND ?" if inclusive else ">= ? AND " + column + " < ?"
        )
        parameters.extend([store_day(start), store_day(end)])
        if funder_reference is not None:
            branch += " AND f.reference = ?"
            parameters.append(funder_reference)
        parts.append(branch + " GROUP BY 1")
    return " UNION ALL ".join(parts), parameters


def movements_between(
    database: Database,
    *,
    start: date,
    end: date,
    funder_reference: str | None = None,
) -> list[Row]:
    """Every debt movement in the window, summed per calendar month and per kind.

    One row per month that saw a movement, with the five amounts in the order of
    :data:`MOVEMENT_ORDER`. A month with nothing in it is absent rather than zero:
    the caller fills the gaps, because only the caller knows the window it asked for.
    """
    union, parameters = _movement_union(start=start, end=end, funder_reference=funder_reference)
    sql = (
        "SELECT month, coalesce(sum(invoiced), 0) AS invoiced, "
        "coalesce(sum(credited), 0) AS credited, coalesce(sum(received), 0) AS received, "
        "coalesce(sum(refunded), 0) AS refunded, "
        "coalesce(sum(written_off), 0) AS written_off "
        f"FROM ({union}) GROUP BY month ORDER BY month"
    )
    return database.query_all(sql, tuple(parameters))


def balance_before(database: Database, *, day: date, funder_reference: str | None = None) -> int:
    """What was owed at the start of a day: every movement before it, added up.

    This is the opening figure a movement report rolls forward from. It is the same
    five movements the monthly sums use, so the opening and the months cannot be
    counted differently.
    """
    union, parameters = _movement_union(
        start=date(1970, 1, 1), end=day, funder_reference=funder_reference, inclusive=False
    )
    sql = (
        "SELECT coalesce(sum(invoiced - credited - received + refunded - written_off), 0) "
        f"FROM ({union})"
    )
    return database.scalar_int(sql, tuple(parameters))


def balances_by_funder(database: Database, *, day: date) -> list[Row]:
    """What each funder owes at the start of a day, from the same five movements.

    The ledger rolls one balance forward month by month; this answers the same
    question across funders instead of across time, and it reads the same union, so a
    funder's balance and the ledger's closing figure cannot be counted differently.
    """
    union, parameters = _movement_union(
        start=date(1970, 1, 1), end=day, funder_reference=None, inclusive=False
    )
    sql = (
        "SELECT funder AS funder, "
        "coalesce(sum(invoiced - credited - received + refunded - written_off), 0) AS balance "
        f"FROM ({union}) GROUP BY funder HAVING balance != 0 ORDER BY balance DESC, funder"
    )
    return database.query_all(sql, tuple(parameters))
