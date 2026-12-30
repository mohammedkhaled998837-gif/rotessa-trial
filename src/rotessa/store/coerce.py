"""Turning SQLite's three storage types back into the types the tool means.

SQLite stores a date as text and a boolean as an integer. Every repository
reads through these helpers, so the interpretation lives in one place: an
instant is UTC text ending in ``Z``, a calendar day is ``YYYY-MM-DD``, and a
flag is exactly 0 or 1.
"""

from __future__ import annotations

from datetime import date, datetime

from rotessa.clock import format_instant, parse_date, parse_instant
from rotessa.errors import StorageError


def instant(text: str | None, *, column: str) -> datetime:
    if text is None:
        raise StorageError(
            f"column {column} holds no timestamp",
            context={"column": column},
        )
    return parse_instant(text, field=column)


def maybe_instant(text: str | None, *, column: str) -> datetime | None:
    return None if text is None else instant(text, column=column)


def store_instant(value: datetime) -> str:
    return format_instant(value)


def day(text: str | None, *, column: str) -> date:
    if text is None:
        raise StorageError(f"column {column} holds no date", context={"column": column})
    return parse_date(text, field=column)


def maybe_day(text: str | None, *, column: str) -> date | None:
    return None if text is None else day(text, column=column)


def store_day(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def flag(value: object, *, column: str) -> bool:
    if value == 1:
        return True
    if value == 0:
        return False
    raise StorageError(
        f"column {column} is not a boolean flag",
        context={"column": column, "value": str(value)},
    )


def store_flag(value: bool) -> int:
    return 1 if value else 0


def opt_str(row: object, column: str) -> str | None:
    """A nullable text column, as text or None.

    Every record mapper needs this, and having one definition means "absent
    means None" is decided in one place rather than forty.
    """
    if not isinstance(row, dict) and not hasattr(row, "keys"):
        raise StorageError("a row is required", context={"column": column})
    value = row[column]  # type: ignore[index]
    return None if value is None else str(value)


def text_or_none(value: str | None) -> str | None:
    """Collapse an empty string to NULL so the database holds one blank value."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
