"""Plans reviewed after they end, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_review_after_end import PlanReviewAfterEndReport


def plan_review_after_end_text(report: PlanReviewAfterEndReport) -> str:
    """By the day the review falls due."""
    body = listing(
        report.rows,
        "Every review falls due on or before the day the plan ends.",
        ["Review due", "Plan ends", "Client", "Version", "Days late"],
        lambda row: [
            row.review_due_on.isoformat(),
            row.ends_on.isoformat(),
            row.client_reference,
            str(row.version),
            str(row.days_late),
        ],
    )
    return (
        f"{body}\n  {report.plans} plans across {report.clients} clients are reviewed after "
        "they have already ended"
    )


def plan_review_after_end_csv(report: PlanReviewAfterEndReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["plan_id", "client_reference", "version", "ends_on", "review_due_on", "days_late"],
        [
            [
                row.plan_id,
                row.client_reference,
                str(row.version),
                row.ends_on.isoformat(),
                row.review_due_on.isoformat(),
                str(row.days_late),
            ]
            for row in report.rows
        ],
    )
