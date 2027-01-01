"""Completed visits with no delivered minutes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_completed_no_minutes import VisitCompletedNoMinutes


def visit_completed_no_minutes_table(report: VisitCompletedNoMinutes) -> ReportTable:
    """By day."""
    return ReportTable(
        fields=["visit_id", "visit_date", "carer_reference", "client_reference", "minutes_booked"],
        rows=[
            (
                row.visit_id,
                row.visit_date.isoformat(),
                row.carer_reference,
                row.client_reference,
                row.minutes_booked,
            )
            for row in report.rows
        ],
        headings=["Day", "Carer", "Client", "Booked minutes"],
        empty="Every completed visit records what was delivered.",
        total=(
            f"{report.visits} completed visits worth {report.minutes} minutes across "
            f"{report.carers} carers record nothing as delivered"
        ),
        display_rows=[
            [
                row.visit_date.isoformat(),
                row.carer_reference,
                row.client_reference,
                str(row.minutes_booked),
            ]
            for row in report.rows
        ],
    )
