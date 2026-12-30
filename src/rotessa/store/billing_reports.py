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
from rotessa.store.billing import INVOICE_COLUMNS, to_record
from rotessa.store.coerce import day
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from rotessa.store.sql import records


def billed_minutes_by_month(database: Database, *, start: date, end: date) -> dict[date, int]:
    """The minutes claimed on the invoices issued in each month of a window.

    A void invoice claims nothing, so it is left out; every other state is a claim the
    agency made and may still be waiting on.
    """
    rows = database.query_all(
        "SELECT period_start, coalesce(sum(minutes_billed), 0) AS minutes FROM invoices "
        "WHERE period_start BETWEEN ? AND ? AND state != 'void' "
        "GROUP BY period_start",
        (start.isoformat(), end.isoformat()),
    )
    counted: dict[date, int] = {}
    for row in rows:
        month = day(str(row["period_start"]), column="invoices.period_start").replace(day=1)
        counted[month] = counted.get(month, 0) + int(str(row["minutes"]))
    return counted


def billed_lines_by_client(database: Database, *, start: date, end: date) -> list[Row]:
    """What each client was billed on the invoices issued in a window, biggest first.

    The line names the client by reference rather than by id, because that is what an
    invoice prints, so the report reads the same reference a funder would.
    """
    return database.query_all(
        "SELECT l.client_reference AS client, count(*) AS lines, "
        "       coalesce(sum(l.minutes), 0) AS minutes, "
        "       coalesce(sum(l.amount_cents), 0) AS amount "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "WHERE i.state != 'void' AND i.period_start BETWEEN ? AND ? "
        "GROUP BY l.client_reference ORDER BY amount DESC, l.client_reference",
        (start.isoformat(), end.isoformat()),
    )


def billed_lines_by_client_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, str, int, int]]:
    """Each client's billed minutes and money in a month, as (month, client, minutes, amount).

    The month is the month the invoice was issued in, which is when the funder was asked, and
    the client is the reference the line prints rather than an id.
    """
    rows = database.query_all(
        "SELECT substr(i.period_start, 1, 7) AS month, l.client_reference AS client, "
        "       coalesce(sum(l.minutes), 0) AS minutes, "
        "       coalesce(sum(l.amount_cents), 0) AS amount "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "WHERE i.state != 'void' AND i.period_start BETWEEN ? AND ? "
        "GROUP BY month, l.client_reference ORDER BY month, amount DESC, l.client_reference",
        (start.isoformat(), end.isoformat()),
    )
    counted: list[tuple[date, str, int, int]] = []
    for row in rows:
        year, number = str(row["month"]).split("-")
        counted.append(
            (
                date(int(year), int(number), 1),
                str(row["client"]),
                int(str(row["minutes"])),
                int(str(row["amount"])),
            )
        )
    return counted


def billed_rate_by_funder_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, str, int, int]]:
    """Each funder's billed minutes and money in a month, as (month, funder, minutes, amount).

    The rate is read from the lines rather than from the funder's contract, because a line is
    what was actually claimed: a funder paying one rate for personal care and another for a
    night call shows the mix in the average, which is the number a review wants.
    """
    rows = database.query_all(
        "SELECT substr(i.period_start, 1, 7) AS month, f.reference AS funder, "
        "       coalesce(sum(l.minutes), 0) AS minutes, "
        "       coalesce(sum(l.amount_cents), 0) AS amount "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state != 'void' AND i.period_start BETWEEN ? AND ? "
        "GROUP BY month, f.reference ORDER BY month, f.reference",
        (start.isoformat(), end.isoformat()),
    )
    counted: list[tuple[date, str, int, int]] = []
    for row in rows:
        year, number = str(row["month"]).split("-")
        counted.append(
            (
                date(int(year), int(number), 1),
                str(row["funder"]),
                int(str(row["minutes"])),
                int(str(row["amount"])),
            )
        )
    return counted


def tax_by_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, int, int, int, int]]:
    """Each month's subtotal, tax and total for the periods that month covers, and the count.

    The month is the month the invoice covers, not the morning it was issued: a March invoice
    typed in April is March's tax, and a report for March that leaves it out says the quarter
    charged less than it did. A void invoice charged nothing, so it is left out.
    """
    rows = database.query_all(
        "SELECT period_start, subtotal_cents, tax_cents, total_cents, credited_cents "
        "FROM invoices WHERE period_start BETWEEN ? AND ? "
        "  AND state != 'void' ORDER BY period_start",
        (start.isoformat(), end.isoformat()),
    )
    counted: dict[date, list[int]] = {}
    for row in rows:
        month = day(str(row["period_start"]), column="invoices.period_start").replace(day=1)
        running = counted.setdefault(month, [0, 0, 0, 0])
        subtotal = int(str(row["subtotal_cents"]))
        tax = int(str(row["tax_cents"]))
        credited = int(str(row["credited_cents"]))
        running[0] += subtotal
        # A credit note takes its share of the tax off the liability; a report that adds the
        # invoice's tax up raw reports tax on money that was given back.
        running[1] += tax_after_credits(
            basis_cents=subtotal + tax, tax_cents=tax, credited_cents=credited
        )
        running[2] += int(str(row["total_cents"]))
        running[3] += 1
    return [
        (month, counted[month][0], counted[month][1], counted[month][2], counted[month][3])
        for month in sorted(counted)
    ]


def issued_by_funder(
    database: Database, *, start: date, end: date
) -> list[tuple[str, date, date, int]]:
    """Each invoice issued in a window: its funder, the period's end, its issue day and total.

    A void invoice was never asked for, so it cannot say how long a period waited to be billed.
    """
    rows = database.query_all(
        "SELECT f.reference AS funder, i.period_end AS period_end, i.issued_on AS issued_on, "
        "       i.total_cents AS total "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.state != 'void' AND i.issued_on IS NOT NULL "
        "  AND i.issued_on BETWEEN ? AND ? ORDER BY i.issued_on, f.reference",
        (start.isoformat(), end.isoformat()),
    )
    return [
        (
            str(row["funder"]),
            day(str(row["period_end"]), column="invoices.period_end"),
            day(str(row["issued_on"]), column="invoices.issued_on"),
            int(str(row["total"])),
        )
        for row in rows
    ]


def issued_invoices_by_month(
    database: Database, *, start: date, end: date
) -> list[tuple[date, int, int, int]]:
    """The invoices issued in each month of a window, as (month, count, total, largest).

    A void invoice is not an invoice the funder ever saw, so it is left out. The largest is
    the biggest single claim, which is what a funder's query about one month is usually
    about.
    """
    rows = database.query_all(
        "SELECT period_start, count(*) AS invoices, coalesce(sum(total_cents), 0) AS total, "
        "       coalesce(max(total_cents), 0) AS largest "
        "FROM invoices WHERE state != 'void' "
        "  AND period_start BETWEEN ? AND ? GROUP BY period_start",
        (start.isoformat(), end.isoformat()),
    )
    counted: dict[date, list[int]] = {}
    for row in rows:
        month = day(str(row["period_start"]), column="invoices.period_start").replace(day=1)
        entry = counted.setdefault(month, [0, 0, 0])
        entry[0] += int(str(row["invoices"]))
        entry[1] += int(str(row["total"]))
        entry[2] = max(entry[2], int(str(row["largest"])))
    return [(month, entry[0], entry[1], entry[2]) for month, entry in sorted(counted.items())]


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
        "SELECT l.id AS line_id, i.number AS number, f.reference AS funder, "
        "l.client_reference AS client_reference, l.minutes AS minutes, "
        "l.rate_cents AS rate_cents, l.amount_cents AS amount "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "WHERE i.period_start BETWEEN ? AND ? AND i.state <> 'void' "
        "AND l.amount_cents <> CAST(ROUND(l.minutes * l.rate_cents / 60.0) AS INTEGER) "
        "ORDER BY i.period_start, i.number, l.position",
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
        "GROUP BY i.id HAVING SUM(l.minutes) > i.minutes_billed "
        "ORDER BY i.period_start, i.number",
        # The columns hold ISO text, so the window goes in as text: a date object would need an
        # adapter, and 3.12 deprecated the one sqlite3 used to have.
        (start.isoformat(), end.isoformat()),
    )


def lines_for_paused_clients(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice line in a window for a client whose care was paused during that period.

    A pause is the client telling the agency not to come. An invoice that bills the whole period
    for that client charges a funder for days nobody was allowed in, and the pause is the one record
    that says so.
    """
    return database.query_all(
        "SELECT l.id AS line_id, i.number AS number, f.reference AS funder, "
        "l.client_reference AS client_reference, l.minutes AS minutes, "
        "p.starts_on AS starts_on, p.ends_on AS ends_on, i.period_start AS period_start, "
        "i.period_end AS period_end "
        "FROM invoice_lines l JOIN invoices i ON i.id = l.invoice_id "
        "JOIN funders f ON f.id = i.funder_id "
        "JOIN clients c ON c.reference = l.client_reference "
        "JOIN client_pauses p ON p.client_id = c.id "
        "WHERE i.period_start BETWEEN ? AND ? AND i.state <> 'void' "
        "AND p.starts_on <= i.period_end AND p.ends_on >= i.period_start "
        "ORDER BY i.period_start, i.number, l.position",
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
    """The money invoiced for periods starting in a window, summed in the database.

    Summed by SQL rather than over a page of invoices: a page has a limit, and a total taken
    from one is a total that silently stops at that limit.
    """
    row = database.query_one(
        "SELECT COALESCE(SUM(total_cents), 0) AS billed FROM invoices "
        "WHERE state != 'void' AND period_start BETWEEN ? AND ?",
        (start.isoformat(), end.isoformat()),
    )
    return 0 if row is None else int(row["billed"] or 0)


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
    """What was invoiced each week of the window, added up in SQL over the live invoices only.

    A void invoice is a claim that was withdrawn, so it is not money invoiced: counting it made
    the cash view say the agency had billed work it had already cancelled. The sum is taken in
    the same statement that filters, so the figure cannot be a figure about a page of rows.
    """
    rows = database.query_all(
        "SELECT date(issued_on, 'weekday 0', '-6 days') AS week, "
        "       coalesce(sum(total_cents), 0) AS amount "
        "FROM invoices WHERE state != 'void' AND issued_on BETWEEN ? AND ? "
        "GROUP BY week ORDER BY week",
        (start.isoformat(), end.isoformat()),
    )
    return [
        (day(str(row["week"]), column="invoices.issued_on"), int(str(row["amount"])))
        for row in rows
    ]
