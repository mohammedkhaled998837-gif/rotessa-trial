"""Settings and the gapless number sequences.

Two kinds of configuration live here. ``settings`` is a key/value table for
values an operator may change (default tax rate, agency name). ``sequences``
tracks the next reference number for clients, funders, carers, invoices and
pay runs.

A number is taken inside the caller's write transaction, after re-reading the
current value under the write lock, so two processes cannot issue the same
invoice number and leave a gap.
"""

from __future__ import annotations

from datetime import date

from rotessa.errors import ConfigError, StorageError
from rotessa.money import parse_rate_bp
from rotessa.store.database import Database

DEFAULT_SETTINGS: dict[str, str] = {
    "agency.name": "Rotessa Home Care",
    "tax.default_bp": "0",
    "rota.period_days": "28",
    "visit.missed_grace_minutes": "120",
    "visit.travel_gap_minutes": "15",
    "visit.cancel_notice_minutes": "1440",
}

SEQUENCE_CLIENT = "client"
SEQUENCE_FUNDER = "funder"
SEQUENCE_CARER = "carer"
SEQUENCE_INVOICE = "invoice"
SEQUENCE_PAY_RUN = "pay_run"


def get_setting(database: Database, key: str) -> str:
    """Read a setting, falling back to its documented default."""
    row = database.query_one("SELECT value FROM settings WHERE key = ?", (key,))
    if row is not None:
        return str(row["value"])
    if key in DEFAULT_SETTINGS:
        return DEFAULT_SETTINGS[key]
    raise ConfigError(
        f"setting {key} is not configured",
        hint="set it with: rotessa settings set " + key + " <value>",
        context={"key": key},
    )


def agency_name(database: Database) -> str:
    """The name printed on what the agency sends out."""
    return get_setting(database, "agency.name").strip()


def default_tax_bp(database: Database) -> int:
    """The configured default tax rate, as basis points.

    Stored as text so an operator can write ``825`` or ``8.25``; both are
    accepted, and anything else is refused rather than defaulted.
    """
    raw = get_setting(database, "tax.default_bp").strip()
    try:
        value = int(raw)
    except ValueError:
        value = parse_rate_bp(raw, field="tax.default_bp")
    if not 0 <= value <= 100_000:
        raise ConfigError(
            "tax.default_bp is outside 0..100000 basis points",
            context={"value": raw},
        )
    return value


def int_setting(database: Database, key: str, *, minimum: int = 0) -> int:
    """A setting read as a whole number, refusing anything below ``minimum``.

    Settings are stored as text so an operator can type them; this is the one
    place that turns one back into a number, so every caller refuses the same
    values with the same message.
    """
    raw = get_setting(database, key).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(
            f"{key} is not a whole number",
            context={"key": key, "value": raw},
        ) from exc
    if value < minimum:
        raise ConfigError(
            f"{key} must be at least {minimum}",
            context={"key": key, "value": raw},
        )
    return value


def set_setting(
    database: Database, key: str, value: str, *, updated_at: str, effective_from: date | None = None
) -> None:
    if not key.strip():
        raise ConfigError("setting key must not be blank")
    if key not in DEFAULT_SETTINGS:
        raise ConfigError(
            f"setting {key} is not a known setting",
            hint="known settings: " + ", ".join(sorted(DEFAULT_SETTINGS)),
            context={"key": key},
        )
    with database.transaction():
        database.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
            "updated_at = excluded.updated_at",
            (key, value, updated_at),
        )
        if key == "tax.default_bp":
            day = effective_from.isoformat() if effective_from else updated_at[:10]
            database.execute(
                """INSERT INTO tax_defaults (effective_from, tax_bp) VALUES (?, ?)
                ON CONFLICT(effective_from, migrated) DO UPDATE SET tax_bp = excluded.tax_bp""",
                (day, default_tax_bp(database)),
            )


def all_settings(database: Database) -> dict[str, str]:
    """Every known setting with its effective value."""
    stored = {
        str(row["key"]): str(row["value"])
        for row in database.query_all("SELECT key, value FROM settings")
    }
    merged = dict(DEFAULT_SETTINGS)
    merged.update({key: value for key, value in stored.items() if key in DEFAULT_SETTINGS})
    return merged


def take_number(database: Database, name: str) -> int:
    """Reserve the next integer in a sequence.

    Must be called inside a write transaction: the read and the increment have
    to happen under the same lock, or two callers can be handed one number.
    """
    if not database.in_transaction:
        raise StorageError(
            "sequence numbers are only issued inside a write transaction",
            hint="wrap the call in database.transaction()",
            context={"sequence": name},
        )
    row = database.query_one("SELECT next_value FROM sequences WHERE name = ?", (name,))
    if row is None:
        database.execute("INSERT INTO sequences (name, next_value) VALUES (?, 1)", (name,))
        value = 1
    else:
        value = int(row["next_value"])
    database.execute("UPDATE sequences SET next_value = ? WHERE name = ?", (value + 1, name))
    return value


def format_client_reference(number: int) -> str:
    return f"CLI-{number:04d}"


def format_funder_reference(number: int) -> str:
    return f"FUN-{number:03d}"


def format_invoice_number(number: int, *, year: int) -> str:
    return f"INV-{year}-{number:05d}"


def format_carer_reference(number: int) -> str:
    return f"CAR-{number:04d}"


def format_pay_run_reference(number: int) -> str:
    return f"PAY-{number:04d}"
