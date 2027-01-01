"""Visits with no task, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_no_task import VisitNoTask


def visit_no_task_table(report: VisitNoTask) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["visit_id", "client_reference", "visit_date", "state", "minutes"],
        rows=[
            (
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.state,
                row.minutes,
            )
            for row in report.rows
        ],
        headings=["Visit", "Client", "Day", "State", "Minutes"],
        empty="Every rostered visit says what the carer is there to do.",
        total=(
            f"{report.visits} of {report.rostered} rostered visits say nothing about what "
            f"the carer is there to do, {report.minutes} minutes"
        ),
    )
