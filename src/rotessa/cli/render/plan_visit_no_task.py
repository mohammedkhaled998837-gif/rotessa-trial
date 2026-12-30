"""Active plan lines with no task, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_visit_no_task import PlanVisitNoTask
from rotessa.domain.timeframe import format_clock


def plan_visit_no_task_text(report: PlanVisitNoTask) -> str:
    """The lines, by client."""
    body = listing(
        report.rows,
        "Every visit on an active plan says what it is for.",
        ["Client", "Plan", "Day", "Starts", "Minutes"],
        lambda row: [
            row.client_reference,
            f"v{row.plan_version}",
            row.weekday,
            format_clock(row.start_minute),
            str(row.minutes),
        ],
    )
    return (
        f"{body}\n  {report.lines} of {report.active_lines} active plan lines say nothing about "
        f"what the visit is for, {report.minutes} minutes a week"
    )


def plan_visit_no_task_csv(report: PlanVisitNoTask) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "plan_version", "weekday", "start", "minutes"],
        [
            [
                row.client_reference,
                str(row.plan_version),
                row.weekday,
                format_clock(row.start_minute),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
