"""Overlapping absences, as a table and as a file."""

from __future__ import annotations

from datetime import date

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.absence_overlap import AbsenceOverlap


def _span(start: date, end: date | None) -> str:
    return f"{start.isoformat()} to {'open' if end is None else end.isoformat()}"


def absence_overlap_table(report: AbsenceOverlap) -> ReportTable:
    """By carer."""
    return ReportTable(
        fields=[
            "carer_reference",
            "first_kind",
            "first_start",
            "first_end",
            "second_kind",
            "second_start",
            "second_end",
        ],
        rows=[
            (
                row.carer_reference,
                row.first_kind,
                row.first_start.isoformat(),
                "" if row.first_end is None else row.first_end.isoformat(),
                row.second_kind,
                row.second_start.isoformat(),
                "" if row.second_end is None else row.second_end.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Carer", "First", "Covers", "Second", "Covers"],
        empty="No carer is away twice on the same day.",
        total=(
            f"{report.pairs} pairs of absences across {report.carers} carers cover the same days"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.first_kind,
                _span(row.first_start, row.first_end),
                row.second_kind,
                _span(row.second_start, row.second_end),
            ]
            for row in report.rows
        ],
    )
