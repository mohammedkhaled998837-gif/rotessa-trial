"""Visits booked to an absent carer, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_during_absence import VisitDuringAbsence


def visit_during_absence_text(report: VisitDuringAbsence) -> str:
    """Every clashing visit, the earliest first."""
    body = listing(
        report.rows,
        "No visit is booked to a carer who was away.",
        ["Visit", "Carer", "Day", "Hours", "Away for"],
        lambda row: [
            row.visit_id,
            row.carer_reference,
            row.visit_date.isoformat(),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            row.absence_kind,
        ],
    )
    return (
        f"{body}\n  {report.visits} visits are booked to {report.carers} absent carers, "
        f"{report.minutes / 60:.1f} hours to cover"
    )


def visit_during_absence_csv(report: VisitDuringAbsence) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "carer_reference", "visit_date", "minutes", "absence_kind"],
        [
            [
                row.visit_id,
                row.carer_reference,
                row.visit_date.isoformat(),
                str(row.minutes),
                row.absence_kind,
            ]
            for row in report.rows
        ],
    )
