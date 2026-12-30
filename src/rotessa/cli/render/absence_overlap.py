"""Overlapping absences, as a table and as a file."""

from __future__ import annotations

from datetime import date

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_overlap import AbsenceOverlap


def _span(start: date, end: date | None) -> str:
    return f"{start.isoformat()} to {'open' if end is None else end.isoformat()}"


def absence_overlap_text(report: AbsenceOverlap) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "No carer is away twice on the same day.",
        ["Carer", "First", "Covers", "Second", "Covers"],
        lambda row: [
            row.carer_reference,
            row.first_kind,
            _span(row.first_start, row.first_end),
            row.second_kind,
            _span(row.second_start, row.second_end),
        ],
    )
    return (
        f"{body}\n  {report.pairs} pairs of absences across {report.carers} carers cover the "
        "same days"
    )


def absence_overlap_csv(report: AbsenceOverlap) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "carer_reference",
            "first_kind",
            "first_start",
            "first_end",
            "second_kind",
            "second_start",
            "second_end",
        ],
        [
            [
                row.carer_reference,
                row.first_kind,
                row.first_start.isoformat(),
                "" if row.first_end is None else row.first_end.isoformat(),
                row.second_kind,
                row.second_start.isoformat(),
                "" if row.second_end is None else row.second_end.isoformat(),
            ]
            for row in report.rows
        ],
    )
