"""Visits no plan line asked for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_without_plan_line import VisitWithoutPlanLineReport


def visit_without_plan_line_table(report: VisitWithoutPlanLineReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["visit_id", "client_reference", "visit_date", "task", "minutes", "state"],
        rows=[
            (
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.task,
                row.minutes,
                row.state,
            )
            for row in report.rows
        ],
        headings=["Visit", "Client", "Day", "Task", "Minutes", "State"],
        empty="Every visit to a planned client came from the plan.",
        total=(
            f"{report.visits} visits to {report.clients} planned clients carry no plan "
            f"line, {report.minutes} minutes of care nobody agreed in the plan"
        ),
    )
