"""Visits with no task, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_no_task import VisitNoTask


def visit_no_task_text(report: VisitNoTask) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every rostered visit says what the carer is there to do.",
        ["Visit", "Client", "Day", "State", "Minutes"],
        lambda row: [
            row.visit_id,
            row.client_reference,
            row.visit_date.isoformat(),
            row.state,
            str(row.minutes),
        ],
    )
    return (
        f"{body}\n  {report.visits} of {report.rostered} rostered visits say nothing about what "
        f"the carer is there to do, {report.minutes} minutes"
    )


def visit_no_task_csv(report: VisitNoTask) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "state", "minutes"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.state,
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
