"""Visits dated after the plan ended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_after_plan_end import VisitAfterPlanEndReport


def visit_after_plan_end_text(report: VisitAfterPlanEndReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No visit is dated after the plan that covers the client ended.",
        ["Client", "Day", "Plan", "Plan ended", "Days after", "Minutes"],
        lambda row: [
            row.client_reference,
            row.visit_date.isoformat(),
            f"v{row.plan_version}",
            row.plan_ends_on.isoformat(),
            str(row.days_after),
            str(row.minutes),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits for {report.clients} clients are dated after their "
        f"plan ended, {report.minutes} minutes of care nobody agreed"
    )


def visit_after_plan_end_csv(report: VisitAfterPlanEndReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "plan_version", "plan_ends_on", "minutes"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                str(row.plan_version),
                row.plan_ends_on.isoformat(),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
