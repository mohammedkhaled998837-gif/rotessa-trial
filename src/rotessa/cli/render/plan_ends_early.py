"""Care plans that end before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_ends_early import PlanEndsEarlyReport


def plan_ends_early_text(report: PlanEndsEarlyReport) -> str:
    """By the day the plan starts."""
    body = listing(
        report.rows,
        "Every plan ends on or after the day it starts.",
        ["Starts", "Ends", "Client", "Version", "Days short"],
        lambda row: [
            row.starts_on.isoformat(),
            row.ends_on.isoformat(),
            row.client_reference,
            str(row.version),
            str(row.days_short),
        ],
    )
    return f"{body}\n  {report.plans} plans across {report.clients} clients end before they start"


def plan_ends_early_csv(report: PlanEndsEarlyReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["plan_id", "client_reference", "version", "starts_on", "ends_on", "days_short"],
        [
            [
                row.plan_id,
                row.client_reference,
                str(row.version),
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_short),
            ]
            for row in report.rows
        ],
    )
