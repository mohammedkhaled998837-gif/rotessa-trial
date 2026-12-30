"""Contracted hours against rostered hours, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_contracts import CarerContract


def _hours(minutes: int) -> str:
    sign = "-" if minutes < 0 else ""
    return f"{sign}{abs(minutes) // 60}.{abs(minutes) % 60:02d}"


def carer_contracts_text(rows: Sequence[CarerContract], *, weeks: int) -> str:
    """Each carer's contracted week against the week the rota gave them."""
    body = listing(
        rows,
        "No active carers on the books.",
        ["Carer", "Name", "Contracted", "Rostered", "Difference"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            _hours(row.contracted_minutes),
            _hours(row.rostered_minutes),
            _hours(row.difference_minutes),
        ],
    )
    short = sum(-row.difference_minutes for row in rows if row.short)
    return f"{body}\n  {short // 60}h {short % 60:02d}m a week short across {weeks} weeks"


def carer_contracts_csv(rows: Sequence[CarerContract]) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "contracted_minutes", "rostered_minutes", "difference_minutes"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.contracted_minutes),
                str(row.rostered_minutes),
                str(row.difference_minutes),
            ]
            for row in rows
        ],
    )
