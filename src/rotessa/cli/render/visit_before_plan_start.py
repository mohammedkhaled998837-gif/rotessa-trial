"""Visits dated before the plan began, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_before_plan_start import VisitBeforePlanStartReport


def visit_before_plan_start_table(report: VisitBeforePlanStartReport) -> ReportTable:
    """By day."""
    return ReportTable(
        fields=[
            "visit_id",
            "visit_date",
            "client_reference",
            "plan_starts_on",
            "days_early",
            "minutes",
        ],
        rows=[
            (
                row.visit_id,
                row.visit_date.isoformat(),
                row.client_reference,
                row.plan_starts_on.isoformat(),
                row.days_early,
                row.minutes,
            )
            for row in report.rows
        ],
        headings=["Day", "Client", "Plan starts", "Days early", "Minutes"],
        empty="Every visit falls on or after the day the plan began.",
        total=(
            f"{report.visits} visits worth {report.minutes} minutes across "
            f"{report.clients} clients are dated before the plan began"
        ),
        display_rows=[
            [
                row.visit_date.isoformat(),
                row.client_reference,
                row.plan_starts_on.isoformat(),
                str(row.days_early),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
