"""Report formats whose CSV columns are exactly the JSON fields, in order."""

from collections.abc import Sequence
from dataclasses import dataclass

from rotessa.cli.render.base import table
from rotessa.cli.render.collection import csv_text


@dataclass(frozen=True, slots=True)
class ReportTable:
    """One set of values with optional display rows for labels, units or combined cells."""

    fields: Sequence[str]
    rows: Sequence[Sequence[object]]
    headings: Sequence[str]
    empty: str
    total: str
    display_rows: Sequence[Sequence[str]] | None = None

    def payload(self) -> list[dict[str, object]]:
        return [dict(zip(self.fields, row, strict=True)) for row in self.rows]

    def _strings(self) -> list[list[str]]:
        return [[str(value) for value in row] for row in self.rows]

    def csv(self) -> str:
        return csv_text(self.fields, self._strings())

    def text(self) -> str:
        cells = self.display_rows if self.display_rows is not None else self._strings()
        body = table(self.headings, cells) if cells else self.empty
        return f"{body}\n  {self.total}"
