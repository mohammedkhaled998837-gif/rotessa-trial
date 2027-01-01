"""Visits dated after the plan ended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_after_plan_end import VisitAfterPlanEndReport


def visit_after_plan_end_table(report: VisitAfterPlanEndReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "visit_id",
            "client_reference",
            "visit_date",
            "plan_version",
            "plan_ends_on",
            "minutes",
        ],
        rows=[
            (
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.plan_version,
                row.plan_ends_on.isoformat(),
                row.minutes,
            )
            for row in report.rows
        ],
        headings=["Client", "Day", "Plan", "Plan ended", "Days after", "Minutes"],
        empty="No visit is dated after the plan that covers the client ended.",
        total=(
            f"{report.visits} visits for {report.clients} clients are dated after their "
            f"plan ended, {report.minutes} minutes of care nobody agreed"
        ),
        display_rows=[
            [
                row.client_reference,
                row.visit_date.isoformat(),
                f"v{row.plan_version}",
                row.plan_ends_on.isoformat(),
                str(row.days_after),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
