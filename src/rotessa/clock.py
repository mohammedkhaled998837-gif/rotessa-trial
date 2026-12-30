"""Time comes from a clock object, never from a bare ``datetime.now()``.

Domain rules depend on the date: a hire that starts today, an invoice that
falls overdue at midnight, a meter reading stamped when it was taken. Passing
a clock in means those rules can be tested at any instant without patching
the standard library, and it means the timezone is decided in one place.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Protocol

from rotessa.errors import InputError, refuse

UTC = timezone.utc


class Clock(Protocol):
    """Anything that can say what time it is."""

    def now(self) -> datetime:
        """The current instant, timezone-aware, in UTC."""

    def today(self) -> date:
        """The current calendar day in the operating timezone."""

    def local(self, moment: datetime) -> datetime:
        """An instant on the operator's calendar, so its day and hour are theirs."""

    def zone(self) -> tzinfo:
        """The operating timezone, for the places that bucket instants into days."""


class SystemClock:
    """The real clock, reporting UTC instants and local calendar days."""

    def __init__(self, local_zone: timezone = UTC) -> None:
        self._local_zone = local_zone

    def now(self) -> datetime:
        return datetime.now(tz=UTC).replace(microsecond=0)

    def today(self) -> date:
        return datetime.now(tz=UTC).astimezone(self._local_zone).date()

    def local(self, moment: datetime) -> datetime:
        return moment.astimezone(self._local_zone)

    def zone(self) -> tzinfo:
        return self._local_zone


class FrozenClock:
    """A clock stopped at a fixed instant, for tests and for replays."""

    def __init__(self, instant: datetime, local_zone: timezone = UTC) -> None:
        if instant.tzinfo is None:
            raise InputError(
                "frozen clock needs an aware instant",
                hint="pass a datetime with tzinfo set",
            )
        self._instant = instant.astimezone(UTC).replace(microsecond=0)
        self._local_zone = local_zone

    def now(self) -> datetime:
        return self._instant

    def today(self) -> date:
        return self._instant.astimezone(self._local_zone).date()

    def local(self, moment: datetime) -> datetime:
        return moment.astimezone(self._local_zone)

    def zone(self) -> tzinfo:
        return self._local_zone

    def advance(self, delta: timedelta) -> None:
        """Move the frozen instant forward, so a test can cross a boundary."""
        self._instant = self._instant + delta


def day_of(moment: datetime, *, zone: tzinfo = UTC) -> date:
    """The calendar day an instant fell on, in the operating timezone.

    A record written at half past midnight in Cairo carries the UTC instant of
    the evening before. Every report that ages something from a timestamp asks
    this question, so it is answered here rather than by slicing the UTC date.
    """
    return moment.astimezone(zone).date()


def parse_date(text: str, *, field: str = "date") -> date:
    """Parse an ISO calendar date, refusing anything else."""
    try:
        return date.fromisoformat(text.strip())
    except ValueError as exc:
        refuse(field, text, f"{field} is not an ISO date", hint="use YYYY-MM-DD", cause=exc)


def parse_instant(text: str, *, field: str = "timestamp") -> datetime:
    """Parse an ISO-8601 instant, accepting a trailing ``Z`` as UTC."""
    raw = text.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        refuse(
            field,
            text,
            f"{field} is not an ISO timestamp",
            hint="use YYYY-MM-DDTHH:MM:SS with an optional +HH:MM offset",
            cause=exc,
        )
    if parsed.tzinfo is None:
        refuse(field, text, f"{field} has no timezone", hint="append Z or an offset such as +02:00")
    return parsed.astimezone(UTC).replace(microsecond=0)


def format_instant(instant: datetime) -> str:
    """Render an instant the way Rotessa stores it: UTC, second precision."""
    return instant.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def days_between(start: date, end: date) -> int:
    """Whole days from ``start`` to ``end``; negative when ``end`` is earlier."""
    return (end - start).days
