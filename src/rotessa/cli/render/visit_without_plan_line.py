"""Visits no plan line asked for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_without_plan_line import VisitWithoutPlanLineReport


def visit_without_plan_line_text(report: VisitWithoutPlanLineReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every visit to a planned client came from the plan.",
        ["Visit", "Client", "Day", "Task", "Minutes", "State"],
        lambda row: [
            row.visit_id,
            row.client_reference,
            row.visit_date.isoformat(),
            row.task,
            str(row.minutes),
            row.state,
        ],
    )
    return (
        f"{body}\n  {report.visits} visits to {report.clients} planned clients carry no plan "
        f"line, {report.minutes} minutes of care nobody agreed in the plan"
    )


def visit_without_plan_line_csv(report: VisitWithoutPlanLineReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "task", "minutes", "state"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.task,
                str(row.minutes),
                row.state,
            ]
            for row in report.rows
        ],
    )
