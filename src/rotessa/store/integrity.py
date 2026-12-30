"""Referential integrity, read from the database rather than assumed.

Every table declares its parents with a foreign key, and SQLite will answer for each of them at
once: ``PRAGMA foreign_key_check`` walks the declared references and returns one row per child
row that points at a parent which is not there. Nothing in the desk can create one through the
normal writes, so a hit means something wrote around them, restored a partial copy, or deleted a
parent without its children.

The check is read-only and takes one pass per declared reference, which is why it belongs on the
same command an operator already runs after a restore rather than on a page they have to
remember.
"""

from __future__ import annotations

from dataclasses import dataclass
from sqlite3 import Row

from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DanglingReference:
    """One child row pointing at a parent that is not there."""

    table: str
    row_id: int
    parent: str
    index: int


@dataclass(frozen=True, slots=True)
class ReferenceReport:
    """Every dangling reference, grouped by the table that holds it."""

    rows: tuple[DanglingReference, ...]

    @property
    def intact(self) -> bool:
        return not self.rows

    @property
    def by_table(self) -> dict[str, int]:
        """How many dangling rows each table holds, worst first."""
        counts: dict[str, int] = {}
        for row in self.rows:
            counts[row.table] = counts.get(row.table, 0) + 1
        return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

    def describe(self) -> str:
        if self.intact:
            return "references: every declared reference has its parent"
        broken = ", ".join(f"{table} ({count})" for table, count in self.by_table.items())
        return f"references: {len(self.rows)} dangling, {broken}"


def check_references(database: Database) -> ReferenceReport:
    """Ask the database which child rows point at a parent that is not there."""
    rows: list[Row] = database.query_all("PRAGMA foreign_key_check")
    return ReferenceReport(
        rows=tuple(
            DanglingReference(
                table=str(row["table"]),
                row_id=int(row["rowid"]),
                parent=str(row["parent"]),
                index=int(row["fkid"]),
            )
            for row in rows
        )
    )
