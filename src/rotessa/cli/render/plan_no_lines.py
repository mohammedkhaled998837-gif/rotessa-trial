"""Active plans with no lines, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_no_lines import PlanNoLines


def plan_no_lines_text(report: PlanNoLines) -> str:
    """The oldest plan first."""
    body = listing(
        report.rows,
        "Every active plan generates visits.",
        ["Client", "Name", "Version", "Started"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.version),
            row.starts_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.plans} active plans carry no lines"


def plan_no_lines_csv(report: PlanNoLines) -> str:
    """The same rows as a file."""
    return csv_text(
        ["plan_id", "client_reference", "client_name", "starts_on", "version"],
        [
            [
                row.plan_id,
                row.client_reference,
                row.client_name,
                row.starts_on.isoformat(),
                str(row.version),
            ]
            for row in report.rows
        ],
    )
