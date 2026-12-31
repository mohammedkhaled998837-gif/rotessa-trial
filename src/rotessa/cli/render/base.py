"""The shapes every renderer shares: money, shares, tables and lists."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from rotessa.money import format_cents


def money(cents: int) -> str:
    return format_cents(cents)


def signed_hours(minutes: int) -> str:
    """Show signed hours and minutes, including corrections shorter than an hour."""
    hours, remainder = divmod(abs(minutes), 60)
    sign = "-" if minutes < 0 else ""
    return f"{sign}{hours}:{remainder:02d}"


def percent(basis_points: int) -> str:
    """Basis points as a percentage with one decimal, the way a report reads."""
    return f"{basis_points / 100:.1f}%"


def table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """A fixed-width table: columns sized to their widest cell."""
    if not rows:
        return "  ".join(headers)
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    lines = ["  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)).rstrip()]
    lines.append("  ".join("-" * width for width in widths))
    for row in rows:
        lines.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip())
    return "\n".join(lines)


def listing(
    records: Sequence[Any],
    empty: str,
    headers: Sequence[str],
    row: Callable[[Any], Sequence[str]],
) -> str:
    """A table of records, or the sentence to print when there are none.

    Every list command answers the same two questions - what are the columns,
    and what do I say when there is nothing - so the shape lives here once.
    """
    if not records:
        return empty
    return table(headers, [row(record) for record in records])
