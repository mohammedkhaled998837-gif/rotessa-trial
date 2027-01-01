"""Visits booked to an absent carer, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_during_absence import VisitDuringAbsence


def visit_during_absence_table(report: VisitDuringAbsence) -> ReportTable:
    """Every clashing visit, the earliest first."""
    return ReportTable(
        fields=["visit_id", "carer_reference", "visit_date", "minutes", "absence_kind"],
        rows=[
            (
                row.visit_id,
                row.carer_reference,
                row.visit_date.isoformat(),
                row.minutes,
                row.absence_kind,
            )
            for row in report.rows
        ],
        headings=["Visit", "Carer", "Day", "Hours", "Away for"],
        empty="No visit is booked to a carer who was away.",
        total=(
            f"{report.visits} visits are booked to {report.carers} absent carers, "
            f"{report.minutes / 60:.1f} hours to cover"
        ),
        display_rows=[
            [
                row.visit_id,
                row.carer_reference,
                row.visit_date.isoformat(),
                signed_hours(row.minutes),
                row.absence_kind,
            ]
            for row in report.rows
        ],
    )
