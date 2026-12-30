"""Carers with no pattern on file, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_no_pattern import CarerNoPattern


def carer_no_pattern_text(report: CarerNoPattern) -> str:
    """The carers, by reference."""
    body = listing(
        report.rows,
        "Every active carer has recorded the days they cannot work.",
        ["Carer", "Name", "Contracted hours", "Skills"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            f"{row.contracted_minutes_per_week / 60:.1f}",
            str(row.skills),
        ],
    )
    return (
        f"{body}\n  {report.carers} of {report.active_carers} active carers have no day they "
        f"cannot work on file, {report.contracted_minutes / 60:.1f} contracted hours a week"
    )


def carer_no_pattern_csv(report: CarerNoPattern) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "contracted_minutes_per_week", "skills"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.contracted_minutes_per_week),
                str(row.skills),
            ]
            for row in report.rows
        ],
    )
