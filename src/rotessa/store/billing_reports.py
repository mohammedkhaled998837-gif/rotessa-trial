"""The report-shaped queries over the invoice tables.

The invoice store reads and writes one invoice; the reports ask the same tables for sums by
month, by funder and by client, and there are enough of those to be their own module. Nothing
here writes anything: every function is a question a report asks, kept beside the store so the
SQL lives in one layer rather than in the reports.
"""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.domain.tax_share import tax_after_credits
from rotessa.store import ledger
from rotessa.store.billing import INVOICE_COLUMNS, to_record
from rotessa.store.coerce import day
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from rotessa.store.sql import records


def billed_minutes_by_month(database: Database, *, start: date, end: date) -> dict[date, int]:
    """Minutes by month of care, with later corrections on their posting dates."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        by_care=True,
        select="""
        SELECT month, sum(direction * i.minutes_billed) AS minutes
        FROM movements m JOIN invoices i ON i.id = m.invoice_id
        WHERE direction != 0 GROUP BY month
    """,
    )
    return {date.fromisoformat(row["month"] + "-01"): int(row["minutes"]) for row in rows}


def unfunded_by_care(database: Database, *, start: date, end: date) -> list[Row]:
    """Minutes beyond the cap on issued bills and their dated reversals."""
    return ledger.movements(
        database,
        start=start,
        end=end,
        by_care=True,
        select="""
        SELECT m.day_on, m.number, m.funder, l.client_reference, l.rate_cents,
               m.direction * l.minutes AS minutes
        FROM movements m JOIN invoice_lines l ON l.invoice_id = m.invoice_id
        WHERE m.direction != 0 AND NOT l.funded AND l.minutes != 0
        ORDER BY m.day_on, m.number, l.position
        """,
    )


def _credit_tax(row: Row) -> int:
    """Tax change from one note, preserving rounding across multiple periods."""
    basis = row["subtotal_cents"] + row["tax_cents"]
    after = row["credits_to_date"]
    before = after + row["amount"]
    return tax_after_credits(
        basis_cents=basis, tax_cents=row["tax_cents"], credited_cents=after
    ) - tax_after_credits(basis_cents=basis, tax_cents=row["tax_cents"], credited_cents=before)


# Run the window over all notes before filtering to the requested months.
# A note in an earlier month can already have consumed a rounding cent.
_CREDITS = """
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


def _line_totals(
    database: Database, start: date, end: date, *, by_funder: bool = False
) -> dict[tuple[date, str], list[int]]:
    """Signed line counts, minutes and pre-tax money by month of care and party.

    A note has no client allocation. Only a single-client invoice identifies
    the client unambiguously. Never charge a whole note to every client.
    """
    party = "m.funder" if by_funder else "l.client_reference"
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        by_care=True,
        select=f"""
        SELECT month, {party} AS party, sum(direction) AS lines,
               sum(direction * l.minutes) AS minutes, sum(direction * l.amount_cents) AS amount
        FROM movements m JOIN invoice_lines l ON l.invoice_id = m.invoice_id
        WHERE direction != 0 GROUP BY month, party
    """,
    )
    totals = {
        (date.fromisoformat(row["month"] + "-01"), str(row["party"])): [
            int(row["lines"]),
            int(row["minutes"]),
            int(row["amount"]),
        ]
        for row in rows
    }
    for row in ledger.movements(database, start=start, end=end, select=_CREDITS):
        key = (
            date.fromisoformat(row["month"] + "-01"),
            str(row["funder" if by_funder else "client"]),
        )
        totals.setdefault(key, [0, 0, 0])[2] += row["amount"] - _credit_tax(row)
    return totals


def billed_lines_by_client(
    database: Database, *, start: date, end: date
) -> list[dict[str, str | int]]:
    """Net billed lines by client, biggest first."""
    totals: dict[str, list[int]] = {}
    for (_, client), values in _line_totals(database, start, end).items():
        entry = totals.setdefault(client, [0, 0, 0])
        for index, value in enumerate(values):
            entry[index] += value
    return [
        {"client": client, "lines": counts[0], "minutes": counts[1], "amount": counts[2]}
        for client, counts in sorted(totals.items(), key=lambda item: (-item[1][2], item[0]))
    ]


def billed_lines_by_client_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, str, int, int]]:
    totals = _line_totals(database, start, end)
    return sorted(
        [(month, client, values[1], values[2]) for (month, client), values in totals.items()],
        key=lambda entry: (entry[0], -entry[3], entry[1]),
    )


def billed_rate_by_funder_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, str, int, int]]:
    totals = _line_totals(database, start, end, by_funder=True)
    return sorted(
        (month, funder, values[1], values[2]) for (month, funder), values in totals.items()
    )


def tax_by_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, int, int, int, int]]:
    """Signed subtotal, tax, payable total and count of new issues by event month."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT month, sum(direction * i.subtotal_cents) AS subtotal,
               sum(direction * i.tax_cents) AS tax, sum(amount) AS total,
               sum(kind = 'invoice') AS issues
        FROM movements m JOIN invoices i ON i.id = m.invoice_id
        WHERE direction != 0 GROUP BY month
    """,
    )
    counted = {
        str(row["month"]): [int(row[k]) for k in ("subtotal", "tax", "total", "issues")]
        for row in rows
    }
    for row in ledger.movements(database, start=start, end=end, select=_CREDITS):
        entry = counted.setdefault(row["month"], [0, 0, 0, 0])
        tax = _credit_tax(row)
        entry[0] += row["amount"] - tax
        entry[1] += tax
        entry[2] += row["amount"]
    return [
        (date.fromisoformat(month + "-01"), values[0], values[1], values[2], values[3])
        for month, values in sorted(counted.items())
    ]


def issued_by_funder(
    database: Database, *, start: date, end: date, issues_only: bool = False, by_care: bool = False
) -> list[tuple[str, date, date, int]]:
    """Signed billing by day. Only actual issues measure a wait to issue."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        by_care=by_care,
        select="""SELECT funder, period_end,
               CASE WHEN kind = 'invoice' THEN issued_on ELSE day_on END AS event_day, billed
        FROM movements
        WHERE kind = 'invoice' OR (NOT ? AND kind IN ('credit', 'void'))
        ORDER BY day_on, funder, seq, number""",
        parameters=(issues_only,),
    )
    return [
        (
            row["funder"],
            date.fromisoformat(row["period_end"]),
            date.fromisoformat(row["event_day"]),
            int(row["billed"]),
        )
        for row in rows
    ]


def issued_invoices_by_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, int, int, int]]:
    """Count and largest of new issues, with signed billing for the month."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT month, sum(kind = 'invoice') AS invoices, sum(billed) AS total,
               max(CASE WHEN kind = 'invoice' THEN billed ELSE 0 END) AS largest
        FROM movements WHERE direction != 0 OR kind = 'credit'
        GROUP BY month ORDER BY month
    """,
    )
    return [
        (date.fromisoformat(row["month"] + "-01"), row["invoices"], row["total"], row["largest"])
        for row in rows
    ]


def period_gaps(database: Database) -> list[Row]:
    """Every stretch of days a funder was never billed for, between two of its invoices.

    A funder is billed for every day of care. Two consecutive invoices that leave days between them
    are days nobody claimed: the visits were delivered, the carer was paid, and the money was never
    asked for. The gap is invisible in the invoice list, which only shows what was billed.
    """
    rows = database.query_all(
        "SELECT f.reference AS funder, a.number AS before_number, a.period_end AS before_end, "
        "b.number AS after_number, b.period_start AS after_start "
        "FROM invoices a JOIN invoices b "
        "ON b.funder_id = a.funder_id AND b.period_start > a.period_end "
        "JOIN funders f ON f.id = a.funder_id "
        "WHERE a.state <> 'void' AND b.state <> 'void' "
        "AND NOT EXISTS (SELECT 1 FROM invoices c WHERE c.funder_id = a.funder_id "
        "AND c.state <> 'void' AND c.id <> a.id AND c.id <> b.id "
        "AND c.period_start > a.period_end AND c.period_end < b.period_start) "
        "ORDER BY f.reference, a.period_end",
    )
    found: list[Row] = []
    for row in rows:
        before = date.fromisoformat(str(row["before_end"]))
        after = date.fromisoformat(str(row["after_start"]))
        gap = (after - before).days - 1
        if gap <= 0:
            continue
        found.append(row)
    return found


def lines_over_the_invoice_total(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice whose lines add up to more than the invoice asks for, in a window.

    The lines are the invoice: their amounts add up to the total the funder is asked for. Lines that
    add up to more bill for care nobody claimed, and the funder's own addition of the page disagrees
    with the figure at the bottom of it.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.total_cents AS total, SUM(l.amount_cents) AS billed "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE i.period_start >= ? AND i.period_start <= ? AND i.state <> 'void' "
        "GROUP BY i.id HAVING SUM(l.amount_cents) > i.total_cents "
        "ORDER BY i.period_start, i.number",
        # The columns hold ISO text, so the window goes in as text: a date object would need an
        # adapter, and 3.12 deprecated the one sqlite3 used to have.
        (start.isoformat(), end.isoformat()),
    )


def line_amount_against_its_rate(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice line whose money is not its minutes at the rate on the line.

    A line is minutes times a rate, and the amount is the product. A line whose amount is something
    else was edited by hand or keyed from a different rate, and the funder adding the page up gets a
    different figure from the one the line claims.
    """
    return database.query_all(
        """SELECT l.id AS line_id, i.number, f.reference AS funder, l.client_reference,
                  l.minutes, l.rate_cents, l.amount_cents AS amount, l.funded,
                  i.id AS invoice_id, i.period_start, i.funder_id, c.id AS client_id
           FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id
           JOIN funders f ON f.id = i.funder_id
           LEFT JOIN clients c ON c.reference = l.client_reference
           WHERE i.period_start BETWEEN ? AND ? AND i.state <> 'void'
           ORDER BY i.period_start, i.number, l.position""",
        # The columns hold ISO text, so the window goes in as text: a date object would need an
        # adapter, and 3.12 deprecated the one sqlite3 used to have.
        (start.isoformat(), end.isoformat()),
    )


def lines_over_the_invoice_minutes(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice whose lines claim more minutes than the invoice says were billed.

    The minutes on the lines are the care the page bills for, and the invoice carries one figure for
    them. Lines that claim more bill for care that was never delivered, and the funder's own count
    disagrees with the total at the bottom of the page.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.minutes_billed AS minutes_billed, SUM(l.minutes) AS on_the_lines "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE i.period_start BETWEEN ? AND ? AND i.state <> 'void' "
        "AND l.funded GROUP BY i.id HAVING SUM(l.minutes) > i.minutes_billed "
        "ORDER BY i.period_start, i.number",
        # The columns hold ISO text, so the window goes in as text: a date object would need an
        # adapter, and 3.12 deprecated the one sqlite3 used to have.
        (start.isoformat(), end.isoformat()),
    )


def lines_for_paused_clients(database: Database, *, start: date, end: date) -> list[Row]:
    """Only funded care actually delivered inside a pause can conflict with it."""
    return database.query_all(
        """SELECT l.id AS line_id, i.number, f.reference AS funder, l.client_reference,
                  i.id AS invoice_id, c.id AS client_id, l.minutes AS billed, t.by_rate,
                  sum(coalesce(a.funded, v.minutes_delivered, v.duration_minutes)) AS minutes,
                  p.starts_on, p.ends_on, i.period_start, i.period_end
           FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id
           JOIN funders f ON f.id = i.funder_id
           JOIN clients c ON c.reference = l.client_reference
           JOIN client_pauses p ON p.client_id = c.id
           JOIN visits v ON v.client_id = c.id AND v.state = 'completed'
             AND v.visit_date BETWEEN p.starts_on AND p.ends_on
             AND v.visit_date BETWEEN i.period_start AND i.period_end
           LEFT JOIN invoice_pricing t ON t.invoice_id = i.id
           LEFT JOIN invoice_visits a ON a.invoice_id = i.id AND a.visit_id = v.id
           WHERE i.period_start BETWEEN ? AND ? AND i.state <> 'void' AND l.funded
             AND (coalesce(t.by_rate, 0) = 0 OR a.rate_cents = l.rate_cents)
             AND coalesce(a.funded, v.minutes_delivered, v.duration_minutes) > 0
           GROUP BY l.id, p.id ORDER BY i.period_start, i.number, l.position""",
        # The columns hold ISO text, so the window goes in as text: a date object would need an
        # adapter, and 3.12 deprecated the one sqlite3 used to have.
        (start.isoformat(), end.isoformat()),
    )


def invoices_past_contract_end(database: Database, *, start: date, end: date) -> list[Row]:
    """Invoices whose period runs past the day their contract ended.

    A void invoice is left out: nothing will be collected on it, so billing it past the end is
    history rather than a decision anybody still has to make.
    """
    return database.query_all(
        "SELECT i.id AS invoice_id, i.number AS number, f.reference AS funder, "
        "i.state AS state, i.period_start AS period_start, i.period_end AS period_end, "
        "i.total_cents AS total_cents, n.ends_on AS ends_on "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "JOIN funder_notices n ON n.funder_id = f.id "
        "WHERE i.period_start <= ? AND i.period_end >= ? AND i.period_end > n.ends_on "
        "AND i.state != 'void' "
        "AND n.ends_on = (SELECT MAX(n2.ends_on) FROM funder_notices n2 WHERE n2.funder_id = f.id) "
        "ORDER BY i.period_start, i.number",
        (end.isoformat(), start.isoformat()),
    )


def billed_between(database: Database, *, start: date, end: date) -> int:
    """Signed billing in the window, without a page limit."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        select="SELECT coalesce(sum(billed), 0) AS billed FROM movements",
    )
    return int(rows[0]["billed"])


def undated_withdrawals(database: Database) -> list[str]:
    """List the invoices whose withdrawal could not be assigned to a date."""
    return [
        str(row["number"])
        for row in database.query_all(
            "SELECT number FROM invoices WHERE state = 'void' AND voided_on IS NULL ORDER BY number"
        )
    ]


def invoices_for_funder(database: Database, funder_id: str) -> list[Invoice]:
    """Every invoice a funder has, oldest period first, with no page limit.

    A statement is a running account: a page of it is not a statement, and a total taken from
    one stops at the limit without saying so.
    """
    rows = database.query_all(
        f"SELECT {INVOICE_COLUMNS} FROM invoices WHERE funder_id = ? ORDER BY period_start, number",
        (funder_id,),
    )
    return records(rows, to_record)


def overlapping_period_invoice(
    database: Database, *, funder_id: str, period_start: date, period_end: date
) -> Invoice | None:
    """The invoice whose period overlaps this one, if any.

    Two periods that share a day bill that day twice. The desk refused only the exactly equal
    period, which left the overlap free to be invoiced again under a different shape.
    """
    row = database.query_one(
        f"SELECT {INVOICE_COLUMNS} FROM invoices WHERE funder_id = ? AND state <> 'void' "
        "AND period_start <= ? AND period_end >= ? "
        "ORDER BY period_start LIMIT 1",
        (funder_id, period_end.isoformat(), period_start.isoformat()),
    )
    return None if row is None else to_record(row)


def draft_invoice_for(database: Database, funder_id: str) -> Invoice | None:
    """The first draft invoice a funder has, if any, read straight from the table.

    A guard that refuses to close a contract because a draft is waiting has to see every draft.
    Reading a page of invoices and looking for one in it can miss the one that matters.
    """
    row = database.query_one(
        f"SELECT {INVOICE_COLUMNS} FROM invoices WHERE funder_id = ? AND state = 'draft' "
        "ORDER BY number LIMIT 1",
        (funder_id,),
    )
    return None if row is None else to_record(row)


def invoice_totals_against_their_lines(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live invoice in the window with its stored totals and the sum of its own lines.

    The line sum is read here rather than in the domain layer so the page is added up by SQLite
    over the rows on the invoice, not over a page of them.
    """
    return database.query_all(
        "SELECT i.number AS number, i.subtotal_cents AS subtotal, i.tax_cents AS tax, "
        "       i.retained_cents AS retained, i.total_cents AS total, "
        "       coalesce((SELECT sum(l.amount_cents) FROM invoice_lines l "
        "                 WHERE l.invoice_id = i.id), 0) AS lines_total "
        "FROM invoices i "
        "WHERE i.period_start BETWEEN ? AND ? AND i.state <> 'void' "
        "ORDER BY i.period_start, i.number",
        (start.isoformat(), end.isoformat()),
    )


def invoiced_by_week(database: Database, *, start: date, end: date) -> list[tuple[date, int]]:
    """Billing by Monday of the week each movement happened."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT date(day_on, 'weekday 0', '-6 days') AS week, sum(billed) AS amount
        FROM movements WHERE direction != 0 OR kind = 'credit' GROUP BY week ORDER BY week
    """,
    )
    return [(day(str(row["week"]), column="movements.day_on"), int(row["amount"])) for row in rows]
