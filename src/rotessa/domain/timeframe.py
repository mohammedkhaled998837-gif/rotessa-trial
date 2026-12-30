"""Time as the rota thinks about it: minutes inside a day, and dates.

A visit happens on a date, inside a window measured in minutes from midnight.
Keeping the window as two integers is what makes overlap a comparison instead
of a parse, and what makes "the window the carer is free in" answerable in one
expression.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError, refuse

MINUTES_PER_DAY = 1440
MINUTES_PER_WEEK = 7 * MINUTES_PER_DAY


def parse_clock(text: str, *, field: str = "time") -> int:
    """Parse ``HH:MM`` (or ``HHMM``) into minutes from midnight."""
    raw = text.strip().replace(".", ":")
    if ":" in raw:
        hours_text, _, minutes_text = raw.partition(":")
    elif len(raw) == 4 and raw.isdigit():
        hours_text, minutes_text = raw[:2], raw[2:]
    else:
        refuse(field, text, f"{field} is not a clock time", hint="use HH:MM, as in 09:30")
    if not hours_text.isdigit() or not minutes_text.isdigit():
        refuse(field, text, f"{field} is not a clock time", hint="use HH:MM, as in 09:30")
    hours, minutes = int(hours_text), int(minutes_text)
    if hours == 24 and minutes == 0:
        return MINUTES_PER_DAY
    if not 0 <= hours <= 23 or not 0 <= minutes <= 59:
        refuse(field, text, f"{field} is outside a day")
    return hours * 60 + minutes


def format_clock(minute: int) -> str:
    """Render minutes from midnight as ``HH:MM``."""
    if not 0 <= minute <= MINUTES_PER_DAY:
        raise InputError(
            "minute is outside a day",
            context={"minute": str(minute)},
        )
    return f"{minute // 60:02d}:{minute % 60:02d}"


@dataclass(frozen=True, slots=True)
class Window:
    """An interval inside one day, half-open at the end."""

    start: int
    end: int

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.end <= MINUTES_PER_DAY:
            raise InputError(
                "a window must start before it ends and stay inside a day",
                context={"start": str(self.start), "end": str(self.end)},
            )

    @property
    def length(self) -> int:
        return self.end - self.start

    def overlaps(self, other: Window) -> bool:
        return self.start < other.end and other.start < self.end

    def contains(self, other: Window) -> bool:
        return self.start <= other.start and other.end <= self.end

    def describe(self) -> str:
        return f"{format_clock(self.start)}-{format_clock(self.end)}"


def week_bounds(day: date) -> tuple[date, date]:
    """The Monday and Sunday of the week containing ``day``."""
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def dates_between(start: date, end: date) -> list[date]:
    """Every date from ``start`` to ``end`` inclusive, refusing a backwards range."""
    if end < start:
        raise InputError(
            "the range ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    span = (end - start).days
    return [start + timedelta(days=offset) for offset in range(span + 1)]


def minute_of_day(moment: object) -> int:
    """Minutes from midnight for a datetime-like value carrying hour and minute."""
    hour = getattr(moment, "hour", None)
    minute = getattr(moment, "minute", None)
    if not isinstance(hour, int) or not isinstance(minute, int):
        raise InputError("a moment must carry hour and minute")
    return hour * 60 + minute
