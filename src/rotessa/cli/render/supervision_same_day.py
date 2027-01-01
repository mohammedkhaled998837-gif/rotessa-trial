"""Carers supervised twice on one day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_same_day import SupervisionSameDayReport


def supervision_same_day_table(report: SupervisionSameDayReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["carer_reference", "held_on", "sessions", "kinds", "supervisors"],
        rows=[
            (
                row.carer_reference,
                row.held_on.isoformat(),
                row.sessions,
                row.kinds,
                row.supervisors,
            )
            for row in report.rows
        ],
        headings=["Carer", "Day", "Sessions", "Kinds", "Supervisors"],
        empty="No carer is supervised twice on one day.",
        total=(
            f"{report.days} carer-days carry more than one supervision, "
            f"{report.extra_sessions} sessions more than there should be, across "
            f"{report.carers} carers"
        ),
    )
