"""Dated changes to a funder's account.

Positive amounts increase debt. A void reverses an issue, while credits and
write-offs remain separately identifiable. Drafts never made a claim. An
undated withdrawal cannot be assigned to a reporting period.
"""

from __future__ import annotations

from datetime import date, timedelta
from sqlite3 import Row

from rotessa.store.database import Database

MOVEMENT_ORDER = ("invoiced", "credited", "received", "refunded", "written_off")

# A first claim belongs beside the care in a comparison. A replacement is a
# new posting. Older rows have no pricing snapshot, so require a dated prior
# withdrawal for the same funder and period before treating one as a reissue.
_CARE_DAY = """
    CASE WHEN COALESCE(
        (SELECT replaces_id IS NOT NULL FROM invoice_pricing WHERE invoice_id = claim.id),
        EXISTS (
            SELECT 1 FROM invoices old
            WHERE old.funder_id = claim.funder_id
              AND old.period_start = claim.period_start AND old.period_end = claim.period_end
              AND old.issued_on IS NOT NULL AND old.voided_on <= claim.issued_on
              AND (old.issued_on < claim.issued_on OR
                   (old.issued_on = claim.issued_on AND old.rowid < claim.rowid))
        )
    ) THEN issued_on ELSE period_start END
"""

# Date and sign each event independently of today's outstanding balance.
_EVENTS = """
WITH events(invoice_id, event_id, day_on, kind, amount, detail, method, seq) AS (
    SELECT id, id, {issue_day}, 'invoice', total_cents,
           period_start || '..' || period_end, NULL, 0 FROM invoices AS claim
    UNION ALL
    SELECT invoice_id, id, issued_on, 'credit', -amount_cents, reason, NULL, 1
    FROM credit_notes
    UNION ALL
    SELECT invoice_id, id, received_on, 'payment', -amount_cents,
           coalesce(nullif(reference, ''), method), method, 2 FROM payments
    UNION ALL
    SELECT invoice_id, id, refunded_on, 'refund', amount_cents, reason, NULL, 3
    FROM invoice_refunds
    UNION ALL
    SELECT invoice_id, id, written_off_on, 'written_off', -amount_cents, reason, NULL, 4
    FROM invoice_write_offs
    UNION ALL
    SELECT id, id, voided_on, 'void', -total_cents, 'invoice voided', NULL, 5
    FROM invoices WHERE voided_on IS NOT NULL
), movements AS (
    SELECT e.*, i.number, i.period_start, i.period_end, i.issued_on, i.due_on,
           f.reference AS funder,
           substr(e.day_on, 1, 7) AS month,
           CASE kind WHEN 'invoice' THEN 1 WHEN 'void' THEN -1 ELSE 0 END AS direction,
           CASE WHEN kind IN ('invoice','void','credit') THEN amount ELSE 0 END AS billed
    FROM events e
    JOIN invoices i ON i.id = e.invoice_id
    JOIN funders f ON f.id = i.funder_id
    WHERE i.issued_on IS NOT NULL AND e.day_on >= ?
"""


# Pay runs have their own account. The original accrual follows the pay
# period. A withdrawal and any replacement are posted when they happen.
_PAY_EVENTS = """
WITH runs AS (
    SELECT p.*, EXISTS(
        SELECT 1 FROM pay_lines earlier
        WHERE earlier.period_start = p.period_start AND earlier.period_end = p.period_end
          AND (earlier.voided_at < p.created_at OR
               (earlier.voided_at = p.created_at AND earlier.rowid < p.rowid
                AND earlier.carer_id = p.carer_id))
    ) AS replacement FROM pay_lines p
), events AS (
    SELECT id, CASE WHEN replacement THEN date(created_at)
           WHEN correction_id IS NOT NULL THEN (SELECT posted_on FROM pay_corrections c
                                                WHERE c.id = runs.correction_id)
           ELSE period_start END AS day_on,
           'run' AS kind, 1 AS direction, 0 AS seq FROM runs
    UNION ALL
    SELECT id, date(voided_at), 'void', -1, 1 FROM pay_lines WHERE voided_at IS NOT NULL
    UNION ALL
    SELECT id, paid_on, 'payment', -1, 2 FROM pay_lines WHERE paid_on IS NOT NULL
), movements AS (
    SELECT e.*, p.id AS event_id, p.carer_id AS number, p.period_end,
           p.minutes * direction AS minutes, p.amount_cents * direction AS amount,
           p.void_reason, p.voided_at
    FROM events e JOIN pay_lines p ON e.id = p.id WHERE e.day_on >= ?
"""


# A correction can have a prior receipt. Reuse the entries already inside
# the requested close, without creating another payment on the new invoice.
_CARRIED = """
, carried AS (
    SELECT replacement.id AS invoice_id, -sum(m.amount) AS reduction
    FROM movements m
    JOIN invoices old ON old.id = m.invoice_id
    JOIN invoices replacement ON replacement.funder_id = old.funder_id
        AND replacement.period_start = old.period_start AND replacement.period_end = old.period_end
        AND replacement.issued_on >= old.voided_on AND replacement.id <> old.id
    WHERE m.direction = 0
    GROUP BY replacement.id
)
"""


def movements(
    database: Database,
    *,
    start: date = date.min,
    end: date = date.max,
    funder_reference: str | None = None,
    invoice_id: str | None = None,
    payroll: bool = False,
    by_care: bool = False,
    select: str = "SELECT * FROM movements ORDER BY day_on, seq, number, event_id",
    parameters: tuple[object, ...] = (),
) -> list[Row]:
    """Read signed movements, optionally grouped by a store-owned SELECT.

    With by_care only the first issue moves to the care period start. The
    actual issue date remains available as issued_on for measuring delays.

    Commands name the last included day. Internally every interval ends just
    before the following midnight. Apply scope before grouping or joining
    lines, so a filter covers all six kinds and no page limit can cut a sum.
    """
    if payroll and (funder_reference is not None or invoice_id is not None):
        raise ValueError("pay runs cannot be filtered by an invoice or funder")
    sql = (
        _PAY_EVENTS if payroll else _EVENTS.format(issue_day=_CARE_DAY if by_care else "issued_on")
    )
    values = [start.isoformat()]
    if end < date.max:
        sql += " AND e.day_on < ?"
        values.append((end + timedelta(days=1)).isoformat())
    if funder_reference is not None:
        sql += " AND f.reference = ?"
        values.append(funder_reference)
    if invoice_id is not None:
        sql += " AND i.id = ?"
        values.append(invoice_id)
    sql += ") "
    if not payroll:
        sql += _CARRIED
    return database.query_all(sql + select, (*values, *parameters))


def movements_between(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[Row]:
    """The ledger's invoiced column is issues less voids. Credits have their own column."""
    return movements(
        database,
        start=start,
        end=end,
        funder_reference=funder_reference,
        select="""
        SELECT month,
            sum(CASE WHEN direction != 0 THEN amount ELSE 0 END) AS invoiced,
            sum(CASE WHEN kind = 'credit' THEN -amount ELSE 0 END) AS credited,
            sum(CASE WHEN kind = 'payment' THEN -amount ELSE 0 END) AS received,
            sum(CASE WHEN kind = 'refund' THEN amount ELSE 0 END) AS refunded,
            sum(CASE WHEN kind = 'written_off' THEN -amount ELSE 0 END) AS written_off
        FROM movements GROUP BY month ORDER BY month
        """,
    )


def balance_before(database: Database, *, day: date, funder_reference: str | None = None) -> int:
    """Every movement before the first instant of the day."""
    if day == date.min:
        return 0
    rows = movements(
        database,
        end=day - timedelta(days=1),
        funder_reference=funder_reference,
        select="SELECT coalesce(sum(amount), 0) AS balance FROM movements",
    )
    return int(rows[0]["balance"])


def balances_by_funder(
    database: Database, *, day: date, funder_reference: str | None = None
) -> list[Row]:
    """The closing balance on the last included day, split by funder."""
    return movements(
        database,
        end=day,
        funder_reference=funder_reference,
        select="""SELECT funder, sum(amount) AS balance FROM movements
        GROUP BY funder HAVING balance != 0 ORDER BY balance DESC, funder""",
    )


def carried_reductions(database: Database, invoice_id: str | None = None) -> dict[str, int]:
    """Cash and adjustments already accounted for on withdrawn versions of a claim.

    The issue and its void cancel. Only their other entries can affect the
    replacement. They stay on their original invoices and dates in the ledger.
    """
    rows = movements(
        database,
        select="""
        SELECT invoice_id AS id, reduction FROM carried WHERE ? IS NULL OR invoice_id = ?
        """,
        parameters=(invoice_id, invoice_id),
    )
    return {row["id"]: row["reduction"] for row in rows}


def aged_balances(database: Database, *, as_of: date) -> list[tuple[str, str, date, int]]:
    """Age the surviving principal of a reissued claim from its original due day.

    A funder's exact care period identifies the claim. Only a dated withdrawal
    followed by a new issue for that same period carries age forward. A change
    in the amount preserves the earlier dates up to the smaller principal.
    """
    rows = movements(
        database,
        end=as_of,
        select="""
        SELECT number, funder, period_start, period_end, issued_on, due_on,
               max(CASE WHEN kind = 'invoice' THEN amount END) AS principal,
               max(CASE WHEN kind = 'void' THEN day_on END) AS withdrawn,
               sum(CASE WHEN direction = 0 THEN amount ELSE 0 END) AS adjustments,
               coalesce((
                   SELECT sum(d.amount_cents) FROM invoice_disputes d
                   WHERE d.invoice_id = m.invoice_id AND d.opened_on <= ?
                     AND (d.resolved_on IS NULL OR d.resolved_on > ?)
               ), 0) AS held
        FROM movements m WHERE due_on IS NOT NULL
        GROUP BY m.invoice_id HAVING principal IS NOT NULL
        ORDER BY issued_on, number
        """,
        parameters=(as_of.isoformat(), as_of.isoformat()),
    )
    withdrawn: dict[tuple[str, str, str], tuple[str, list[tuple[date, int]], int]] = {}
    balances: list[tuple[str, str, date, int]] = []
    for row in rows:
        key = (row["funder"], row["period_start"], row["period_end"])
        previous = withdrawn.pop(key, None)
        principal = int(row["principal"])
        adjustments = int(row["adjustments"])
        parts: list[tuple[date, int]] = []
        if previous is not None and previous[0] <= row["issued_on"]:
            adjustments += previous[2]
            for due, amount in previous[1]:
                carried = min(principal, amount)
                if carried:
                    parts.append((due, carried))
                    principal -= carried
        if principal:
            parts.append((date.fromisoformat(row["due_on"]), principal))
        if row["withdrawn"]:
            withdrawn[key] = (row["withdrawn"], parts, adjustments)
            continue
        # As with a lump receipt, settle the oldest due amount first.
        reduction = row["held"] - adjustments
        for due, amount in parts:
            remaining = max(0, amount - reduction)
            reduction = max(0, reduction - amount)
            if remaining and due <= as_of:
                balances.append((row["number"], row["funder"], due, remaining))
    return sorted(balances, key=lambda entry: (entry[2], entry[0]))
