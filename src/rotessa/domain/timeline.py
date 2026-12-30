"""The one rule about a day that has not happened yet.

A record is a statement about the past: a dose that was given, money that arrived, an incident that
occurred, a course that was completed. Each of those takes a date, and each of them can be given a
date in the future by a mistyped year. The rule that refuses it is one rule, so it is written here
once and every caller uses it, rather than each function carrying its own copy of the comparison.
"""

from __future__ import annotations

from datetime import date

from rotessa.errors import InputError


def refuse_future(
    day: date,
    *,
    today: date,
    field: str,
    message: str,
    hint: str | None = None,
) -> None:
    """Refuse a day after today, with the caller's own words for what it was recording."""
    if day <= today:
        return
    context = {field: day.isoformat(), "today": today.isoformat()}
    if hint is None:
        raise InputError(message, context=context)
    raise InputError(message, hint=hint, context=context)
