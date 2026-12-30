"""Visits finished without a note, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_no_note import VisitNoNote


def _share(value: float | None) -> str:
    """A share of the carer's completed visits, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def visit_no_note_text(report: VisitNoNote) -> str:
    """Every carer with a visit left un-noted, the worst share first."""
    body = listing(
        report.rows,
        "Every completed visit carries a note.",
        ["Carer", "No note", "Completed", "Share"],
        lambda row: [
            row.carer_reference,
            str(row.without_note),
            str(row.completed),
            _share(row.share),
        ],
    )
    return (
        f"{body}\n  {report.without_note} completed visits carry no note across "
        f"{report.carers} carers"
    )


def visit_no_note_csv(report: VisitNoNote) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "without_note", "completed", "share"],
        [
            [
                row.carer_reference,
                str(row.without_note),
                str(row.completed),
                "" if row.share is None else f"{row.share:.3f}",
            ]
            for row in report.rows
        ],
    )
