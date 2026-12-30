"""Which funders had no invoice issued in the window.

The funder collection report says how much of what was billed came back and the new business report
says who arrived. Neither says who went quiet: a funder with no invoice for a quarter is income that
stopped unrecorded, and the total can look steady because another funder grew.

A funder counts as dormant when the desk still holds them and no invoice was issued in the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DormantFunder:
    """One funder with nothing issued."""

    funder_reference: str


@dataclass(frozen=True, slots=True)
class FunderDormant:
    """The funders with nothing issued, and how many are on the books."""

    funders_on_books: int
    rows: tuple[DormantFunder, ...]

    @property
    def dormant(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the funders on the books that issued nothing."""
        if self.funders_on_books == 0:
            return None
        return self.dormant / self.funders_on_books


def funder_dormant(database: Database, *, start: date, end: date) -> FunderDormant:
    """Which funders had no invoice issued in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    funders = party_store.list_funders(database)
    issued = {
        reference
        for reference, _, _, _ in billing_reports.issued_by_funder(
            database, start=start, end=end, issues_only=True
        )
    }

    rows = [
        DormantFunder(funder_reference=funder.reference)
        for funder in funders
        if funder.reference not in issued
    ]
    rows.sort(key=lambda row: row.funder_reference)
    return FunderDormant(funders_on_books=len(funders), rows=tuple(rows))
