"""Pay lines: what each carer is owed for a period, and where that stands.

Pay shares the minutes with an invoice and nothing else, so it lives in its own
module: the funder's money and the carer's money are separate agreements, and one
file holding both was the largest in the tree.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo
from sqlite3 import Row

from rotessa.clock import UTC
from rotessa.store import coerce, ledger
from rotessa.store.database import Database
from rotessa.store.records import PayLine
from rotessa.store.rows import RowLike


def insert_pay_line(database: Database, line: PayLine) -> None:
    database.execute(
        "INSERT INTO pay_lines "
        "(id, carer_id, period_start, period_end, visits, minutes, amount_cents, created_at, "
        "created_by, correction_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            line.id,
            line.carer_id,
            line.period_start.isoformat(),
            line.period_end.isoformat(),
            line.visits,
            line.minutes,
            line.amount_cents,
            coerce.store_instant(line.created_at),
            line.created_by,
            line.correction_id,
        ),
    )


def pay_line_to_record(row: RowLike) -> PayLine:
    fields = dict(row)
    return PayLine(
        id=str(row["id"]),
        carer_id=str(row["carer_id"]),
        period_start=coerce.day(str(row["period_start"]), column="pay_lines.period_start"),
        period_end=coerce.day(str(row["period_end"]), column="pay_lines.period_end"),
        visits=int(str(row["visits"])),
        minutes=int(str(row["minutes"])),
        amount_cents=int(str(row["amount_cents"])),
        created_at=coerce.instant(str(row["created_at"]), column="pay_lines.created_at"),
        created_by=str(row["created_by"]),
        correction_id=fields.get("correction_id"),
        corrected_on=coerce.maybe_day(fields.get("posted_on"), column="pay_corrections.posted_on"),
        visit_id=fields.get("visit_id"),
        rate_cents=fields.get("rate_cents"),
        paid_on=coerce.maybe_day(row["paid_on"], column="pay_lines.paid_on"),
        paid_by=None if row["paid_by"] is None else str(row["paid_by"]),
        payment_reference=(
            None if row["payment_reference"] is None else str(row["payment_reference"])
        ),
    )


def void_pay_lines(
    database: Database,
    *,
    period_start: date,
    period_end: date,
    voided_by: str,
    reason: str,
    at: str,
) -> int:
    """Withdraw every live line in a period, keeping the lines themselves."""
    rows = database.query_all(
        "SELECT id FROM pay_lines WHERE period_start = ? AND period_end = ? AND voided_at IS NULL",
        (period_start.isoformat(), period_end.isoformat()),
    )
    for row in rows:
        database.execute(
            "UPDATE pay_lines SET voided_at = ?, voided_by = ?, void_reason = ? WHERE id = ?",
            (at, voided_by, reason, str(row["id"])),
        )
    return len(rows)


_WITH_CORRECTIONS = """
    SELECT p.*, c.posted_on, c.visit_id, c.rate_cents
    FROM pay_lines p LEFT JOIN pay_corrections c ON c.id = p.correction_id
"""


def pay_lines_for_period(
    database: Database, *, period_start: date, period_end: date
) -> list[PayLine]:
    rows = database.query_all(
        _WITH_CORRECTIONS + "WHERE period_start = ? AND period_end = ? "
        "AND voided_at IS NULL ORDER BY carer_id, c.posted_on, p.rowid",
        (period_start.isoformat(), period_end.isoformat()),
    )
    return [pay_line_to_record(row) for row in rows]


def mark_paid(
    database: Database,
    *,
    period_start: date,
    period_end: date,
    paid_on: date,
    paid_by: str,
    reference: str | None,
) -> int:
    """Record that the live lines of one period were paid, and how many."""
    rows = database.query_all(
        "SELECT id FROM pay_lines WHERE period_start = ? AND period_end = ? "
        "AND voided_at IS NULL AND paid_on IS NULL",
        (period_start.isoformat(), period_end.isoformat()),
    )
    for row in rows:
        database.execute(
            "UPDATE pay_lines SET paid_on = ?, paid_by = ?, payment_reference = ? WHERE id = ?",
            (paid_on.isoformat(), paid_by, reference, str(row["id"])),
        )
    return len(rows)


def unpaid_pay_lines(database: Database, *, as_of: date) -> list[PayLine]:
    """Pay periods still owed on the named date, oldest period first."""
    rows = ledger.movements(
        database,
        end=as_of,
        payroll=True,
        select="""
            SELECT p.* FROM pay_lines p
            JOIN (SELECT id FROM movements GROUP BY id HAVING sum(direction) > 0) m
              ON m.id = p.id
            WHERE p.period_end <= ? ORDER BY p.period_start, p.carer_id
        """,
        parameters=(as_of.isoformat(),),
    )
    return [pay_line_to_record(row) for row in rows]


def paid_without_reference(database: Database) -> list[PayLine]:
    """Live lines marked paid with no reference to the payment that settled them."""
    rows = database.query_all(
        "SELECT * FROM pay_lines WHERE voided_at IS NULL AND paid_on IS NOT NULL "
        "AND (payment_reference IS NULL OR trim(payment_reference) = '') "
        "ORDER BY paid_on, carer_id"
    )
    return [pay_line_to_record(row) for row in rows]


def voided_between(
    database: Database, *, start: date, end: date, zone: tzinfo = UTC
) -> list[tuple[date, str, int, int, str]]:
    """Lines withdrawn in a window: when, which carer, minutes, money and reason.

    A withdrawn line is kept on purpose, so a correction can be read after the fact. The window
    is on the day it was withdrawn, not on the period it covered, and that day is the operator's:
    a line withdrawn after local midnight belongs to the morning it was withdrawn, not to the
    evening before it in UTC.
    """
    rows = ledger.movements(
        database,
        payroll=True,
        select="""
            SELECT voided_at, number AS carer_id, -minutes AS minutes, -amount AS amount_cents,
                   void_reason FROM movements WHERE kind = 'void' ORDER BY voided_at, number
        """,
    )
    kept = [
        row
        for row in rows
        if start
        <= coerce.instant(str(row["voided_at"]), column="pay_lines.voided_at")
        .astimezone(zone)
        .date()
        <= end
    ]
    return [
        (
            coerce.instant(str(row["voided_at"]), column="pay_lines.voided_at")
            .astimezone(zone)
            .date(),
            str(row["carer_id"]),
            int(str(row["minutes"])),
            int(str(row["amount_cents"])),
            str(row["void_reason"] or ""),
        )
        for row in kept
    ]


def covering_between(database: Database, *, start: date, end: date) -> list[PayLine]:
    """Every live line whose pay period overlaps a window, paid or not.

    A carer is covered by a period if any part of it falls in the window, so a
    weekly run that straddles the window's edge counts as covering it.
    """
    rows = database.query_all(
        "SELECT * FROM pay_lines WHERE voided_at IS NULL AND correction_id IS NULL "
        "AND period_start <= ? AND period_end >= ? ORDER BY period_start, carer_id",
        (end.isoformat(), start.isoformat()),
    )
    return [pay_line_to_record(row) for row in rows]


@dataclass(frozen=True, slots=True)
class PayMovement:
    """One change to carer pay. Costs and hours reverse together."""

    day_on: date
    period_end: date
    carer_id: str
    kind: str
    minutes: int
    amount_cents: int


def pay_movements(
    database: Database, *, start: date, end: date, include_payments: bool = False
) -> list[PayMovement]:
    """Accruals and withdrawals, plus transfers when reconciling unpaid pay."""
    rows = ledger.movements(
        database,
        start=start,
        end=end,
        payroll=True,
        select="SELECT * FROM movements WHERE kind <> 'payment' OR ? ORDER BY day_on, seq, number",
        parameters=(include_payments,),
    )
    return [
        PayMovement(
            date.fromisoformat(row["day_on"]),
            date.fromisoformat(row["period_end"]),
            row["number"],
            row["kind"],
            row["minutes"],
            row["amount"],
        )
        for row in rows
    ]


def pay_lines_in(database: Database, *, start: date, end: date) -> list[PayLine]:
    """Every live line whose pay period sits inside a window, paid or not.

    The pack is a picture of a period, so it shows what the agency owed for that
    period and whether it was paid, rather than only the lines that happened to
    be paid inside it.
    """
    rows = database.query_all(
        _WITH_CORRECTIONS + "WHERE voided_at IS NULL "
        "AND period_start >= ? AND period_end <= ? "
        "ORDER BY period_start, carer_id, c.posted_on, p.rowid",
        (start.isoformat(), end.isoformat()),
    )
    return [pay_line_to_record(row) for row in rows]


def paid_without_visits(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live pay line in a window that pays money for no visits at all.

    A pay line is what a carer is paid for the visits they delivered. One that carries money and
    zero visits is a payment nothing supports: a hand adjustment, a duplicated period, or a rate
    applied to a run that was never worked.
    """
    return database.query_all(
        "SELECT id AS pay_line_id, carer_id AS carer, period_start AS period_start, "
        "period_end AS period_end, amount_cents AS amount "
        "FROM pay_lines WHERE period_start >= ? AND period_start <= ? AND voided_at IS NULL "
        "AND correction_id IS NULL AND visits = 0 AND amount_cents > 0 "
        "ORDER BY period_start, carer_id",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def overlapping_periods(database: Database) -> list[Row]:
    """Every pair of live pay lines for one carer whose periods overlap.

    Two live lines for the same fortnight are refused by the table itself. Two lines whose periods
    only overlap - a week inside a fortnight - are allowed, and they pay the same visits twice.
    """
    return database.query_all(
        "SELECT a.carer_id AS carer, a.period_start AS first_start, a.period_end AS first_end, "
        "b.period_start AS second_start, b.period_end AS second_end, "
        "a.amount_cents + b.amount_cents AS paid "
        "FROM pay_lines a JOIN pay_lines b ON b.carer_id = a.carer_id AND b.id > a.id "
        "WHERE a.voided_at IS NULL AND b.voided_at IS NULL "
        "AND a.correction_id IS NULL AND b.correction_id IS NULL "
        "AND a.period_start <= b.period_end AND b.period_start <= a.period_end "
        "ORDER BY a.carer_id, a.period_start, b.period_start",
    )


def amount_against_the_rate(database: Database, *, start: date, end: date) -> list[Row]:
    """Every live pay line in a window with the minutes it pays and the carer's base rate.

    A pay line is minutes times a rate. The rate is the carer's own, unless a scheduled change
    came in before the period closed, in which case the schedule prices it. The report compares the
    money on the line with the money that arithmetic gives, so the rows carry both sides.
    """
    return database.query_all(
        "SELECT p.id AS pay_line_id, p.carer_id AS carer, c.reference AS carer_reference, "
        "p.period_start, p.period_end, p.minutes, p.amount_cents AS amount, "
        "p.correction_id, "
        "c.pay_rate_cents AS base_rate "
        "FROM pay_lines p JOIN carers c ON c.id = p.carer_id "
        "WHERE p.period_start >= ? AND p.period_start <= ? AND p.voided_at IS NULL "
        "ORDER BY p.period_start, c.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def paid_after_being_voided(database: Database, *, start: date, end: date) -> list[Row]:
    """Every voided pay line in a window that still records the money as paid.

    A voided line is one the agency withdrew: it should not be paid. A line that carries both a
    void and a payment day says the money left anyway, and the pay report counts it while the pay
    run does not.
    """
    return database.query_all(
        "SELECT p.id AS pay_line_id, c.reference AS carer_reference, "
        "p.period_start AS period_start, "
        "p.period_end AS period_end, p.amount_cents AS amount, p.paid_on AS paid_on, "
        "p.voided_at AS voided_at, p.void_reason AS void_reason "
        "FROM pay_lines p JOIN carers c ON c.id = p.carer_id "
        "WHERE p.period_start >= ? AND p.period_start <= ? AND p.voided_at IS NOT NULL "
        "AND p.paid_on IS NOT NULL "
        "ORDER BY p.period_start, c.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def covered_at_close(database: Database, start: date, end: date) -> set[str]:
    """A later withdrawal cannot leave a previously covered month without a run."""
    rows = ledger.movements(
        database,
        end=end,
        payroll=True,
        select="""SELECT p.carer_id FROM movements m JOIN pay_lines p ON p.id = m.id
                  WHERE p.period_end >= ? AND p.period_start <= ? AND p.correction_id IS NULL
                    AND m.kind <> 'payment'
                  GROUP BY p.id HAVING sum(m.direction) > 0""",
        parameters=(start.isoformat(), end.isoformat()),
    )
    return {row["carer_id"] for row in rows}
