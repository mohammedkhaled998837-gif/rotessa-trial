"""The two shapes a pack page is made of: a file and a row."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, slots=True)
class PackFile:
    """One file in the pack: a header row and the rows under it."""

    name: str
    rows: tuple[tuple[str, ...], ...]

    @property
    def data_rows(self) -> int:
        return max(len(self.rows) - 1, 0)


def _row(*values: object) -> tuple[str, ...]:
    """One CSV row: a day as ISO text, nothing as an empty cell, the rest as text."""
    cells: list[str] = []
    for value in values:
        if value is None:
            cells.append("")
        elif isinstance(value, date):
            cells.append(value.isoformat())
        else:
            cells.append(str(value))
    return tuple(cells)
