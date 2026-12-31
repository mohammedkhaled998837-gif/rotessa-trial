"""Dated contract changes and the pricing record attached to a draft."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from datetime import date
from sqlite3 import Row

from rotessa.errors import RuleError
from rotessa.store.database import Database
from rotessa.store.records import Funder
from rotessa.store.settings import DEFAULT_SETTINGS

# A null cap is unlimited. An empty schedule means no history for that day.
Schedule = tuple[tuple[str, int | None], ...]


def value_on(schedule: Schedule, day: date, term: str) -> int | None:
    key = day.isoformat()
    for start, value in reversed(schedule):
        if start <= key:
            return value
    raise RuleError(
        f"{term} history not recorded for {key}",
        hint="check the original agreement before billing this period",
    )


@dataclass(frozen=True, slots=True)
class Pricing:
    tax: Schedule
    retention: Schedule
    cap: Schedule
    tax_reason: str = ""
    replaces_id: str | None = None
    replaces_number: str | None = None
    description: str = ""
    notice: str = ""
    by_rate: bool = False

    def cap_on(self, day: date) -> int | None:
        return value_on(self.cap, day, "weekly cap")

    def retention_on(self, day: date) -> int:
        value = value_on(self.retention, day, "retention")
        if value is None:
            raise RuleError(f"percentage not recorded for {day}")
        return value

    def tax_on(self, day: date) -> int:
        value = value_on(self.tax, day, "default tax")
        if value is None:
            raise RuleError(f"percentage not recorded for {day}")
        return value

    def payload(self) -> dict[str, object]:
        fields = asdict(self)
        del fields["by_rate"]
        del fields["notice"]
        return fields


def changes(database: Database, funder_id: str) -> list[Row]:
    return database.query_all(
        """SELECT term, effective_from, value, migrated FROM funder_pricing_changes
           WHERE funder_id = ? ORDER BY effective_from, migrated DESC, term""",
        (funder_id,),
    )


def agree(database: Database, funder_id: str, term: str, day: date, value: int | None) -> None:
    database.execute(
        """INSERT INTO funder_pricing_changes (funder_id, term, effective_from, value)
           VALUES (?, ?, ?, ?) ON CONFLICT(funder_id, term, effective_from, migrated)
           DO UPDATE SET value = excluded.value""",
        (funder_id, term, day.isoformat(), value),
    )


def _span(rows: list[Row], base: int | None, start: date, end: date) -> Schedule:
    """Keep the opening term and changes through the last day, including quiet days."""
    first = start.isoformat()
    last = end.isoformat()
    values: dict[str, int | None] = {}
    if not any(row["migrated"] for row in rows):
        values[first] = base
    for row in rows:
        key = row["effective_from"]
        if key <= last:
            values[max(first, key)] = row["value"]
    return tuple(values.items())


def for_period(
    database: Database, funder: Funder, start: date, end: date, *, cap_start: date | None = None
) -> Pricing:
    rows = changes(database, funder.id)
    taxes = database.query_all(
        """SELECT effective_from, tax_bp AS value, migrated FROM tax_defaults
           ORDER BY effective_from, migrated DESC"""
    )
    return Pricing(
        tax=_span(taxes, int(DEFAULT_SETTINGS["tax.default_bp"]), start, end),
        retention=_span(
            [r for r in rows if r["term"] == "retention"], funder.retained_bp, start, end
        ),
        cap=_span(
            [r for r in rows if r["term"] == "cap"],
            funder.funded_minutes_per_week,
            cap_start or start,
            end,
        ),
    )


def funder_on(database: Database, funder: Funder, day: date) -> Funder:
    terms = for_period(database, funder, day, day)
    return replace(
        funder, retained_bp=terms.retention_on(day), funded_minutes_per_week=terms.cap_on(day)
    )


def last_withdrawn(database: Database, funder_id: str, start: date, end: date) -> Row | None:
    return database.query_one(
        """SELECT id, number FROM invoices
           WHERE funder_id = ? AND period_start = ? AND period_end = ?
             AND state = 'void' AND issued_on IS NOT NULL ORDER BY rowid DESC LIMIT 1""",
        (funder_id, start.isoformat(), end.isoformat()),
    )


def save(database: Database, invoice_id: str, terms: Pricing) -> None:
    schedule = json.dumps([terms.tax, terms.retention, terms.cap], separators=(",", ":"))
    database.execute(
        """INSERT INTO invoice_pricing
           (invoice_id, replaces_id, schedule, tax_reason, description, notice, by_rate)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            invoice_id,
            terms.replaces_id,
            schedule,
            terms.tax_reason,
            terms.description,
            terms.notice,
            terms.by_rate,
        ),
    )


def for_invoice(database: Database, invoice_id: str) -> Pricing | None:
    row = database.query_one(
        """SELECT p.*, i.number FROM invoice_pricing p
           LEFT JOIN invoices i ON i.id = p.replaces_id WHERE p.invoice_id = ?""",
        (invoice_id,),
    )
    if row is None:
        return None
    tax, retention, cap = json.loads(row["schedule"])
    return Pricing(
        tax=tuple((d, v) for d, v in tax),
        retention=tuple((d, v) for d, v in retention),
        cap=tuple((d, v) for d, v in cap),
        tax_reason=row["tax_reason"],
        replaces_id=row["replaces_id"],
        replaces_number=row["number"],
        description=row["description"],
        notice=row["notice"],
        by_rate=bool(row["by_rate"]),
    )


def migration_notices(database: Database) -> list[str]:
    rows = database.query_all(
        """SELECT DISTINCT f.reference, c.effective_from FROM funder_pricing_changes c
           JOIN funders f ON f.id = c.funder_id WHERE migrated = 1 ORDER BY f.reference"""
    )
    notices = [
        f"{r['reference']}: retention and weekly cap history not recorded "
        f"before {r['effective_from']}"
        for r in rows
    ]
    tax = database.query_one("SELECT effective_from FROM tax_defaults WHERE migrated = 1")
    if tax:
        notices.append(f"default tax history not recorded before {tax['effective_from']}")
    count = database.scalar_int(
        """SELECT count(*) FROM invoices i LEFT JOIN invoice_pricing p ON i.id = p.invoice_id
           WHERE p.invoice_id IS NULL"""
    )
    if count:
        notices.append(f"{count} existing invoice(s): original pricing terms not recorded")
    return notices
