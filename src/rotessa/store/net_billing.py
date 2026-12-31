"""Billing without sales tax, for every figure that calls it the agency's own money.

The tax on a bill is collected for somebody else, so it is no part of a margin or of what an hour
earned. Retention is: the funder pays it later. Credits carry the tax of the bill they reduce.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.domain.tax_share import tax_after_credits
from rotessa.store import ledger
from rotessa.store.database import Database

# Run the window over all notes before filtering to the requested months.
# A note in an earlier month can already have consumed a rounding cent.
CREDITS = """
    SELECT m.*, i.subtotal_cents, i.tax_cents,
           (SELECT CASE WHEN count(DISTINCT l.client_reference) = 1
                        THEN min(l.client_reference) ELSE 'Unallocated' END
            FROM invoice_lines l WHERE l.invoice_id = i.id) AS client,
           c.credits_to_date
    FROM movements m JOIN invoices i ON i.id = m.invoice_id
    JOIN (
        SELECT id, sum(amount_cents) OVER (
            PARTITION BY invoice_id ORDER BY issued_on, id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS credits_to_date FROM credit_notes
    ) c ON c.id = m.event_id
    WHERE m.kind = 'credit'
"""


def credit_tax(row: Row) -> int:
    """Tax change from one note, preserving rounding across multiple periods."""
    basis = row["subtotal_cents"] + row["tax_cents"]
    after = row["credits_to_date"]
    before = after + row["amount"]
    return tax_after_credits(
        basis_cents=basis, tax_cents=row["tax_cents"], credited_cents=after
    ) - tax_after_credits(basis_cents=basis, tax_cents=row["tax_cents"], credited_cents=before)


def net_by_funder_month(
    database: Database, *, start: date, end: date, by_care: bool = False
) -> list[tuple[str, str, int]]:
    """Signed billing without tax, as (month, funder, amount), the biggest first in a month."""
    issued = ledger.movements(
        database,
        start=start,
        end=end,
        by_care=by_care,
        select="""
        SELECT m.month, m.funder, sum(m.direction * i.subtotal_cents) AS amount
        FROM movements m JOIN invoices i ON i.id = m.invoice_id
        WHERE m.direction != 0 GROUP BY m.month, m.funder
        """,
    )
    totals = {(str(row["month"]), str(row["funder"])): int(row["amount"]) for row in issued}
    for row in ledger.movements(database, start=start, end=end, select=CREDITS):
        key = (str(row["month"]), str(row["funder"]))
        totals[key] = totals.get(key, 0) + row["amount"] - credit_tax(row)
    return sorted(
        ((month, funder, amount) for (month, funder), amount in totals.items()),
        key=lambda entry: (entry[0], -entry[2], entry[1]),
    )


def net_by_funder(
    database: Database, *, start: date, end: date, by_care: bool = False
) -> dict[str, int]:
    """The same figure for the whole window."""
    totals: dict[str, int] = {}
    for _, funder, amount in net_by_funder_month(database, start=start, end=end, by_care=by_care):
        totals[funder] = totals.get(funder, 0) + amount
    return totals
