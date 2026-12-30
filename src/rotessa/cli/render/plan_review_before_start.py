"""Plans reviewed before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_review_before_start import PlanReviewBeforeStart


def plan_review_before_start_text(report: PlanReviewBeforeStart) -> str:
    """By client."""
    body = listing(
        report.rows,
        "Every plan comes due for review after it starts.",
        ["Client", "Plan", "Starts", "Review due", "Days early"],
        lambda row: [
            row.client_reference,
            f"v{row.version}",
            row.starts_on.isoformat(),
            row.review_due_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.plans} plans for {report.clients} clients come due for review before "
        "they start"
    )


def plan_review_before_start_csv(report: PlanReviewBeforeStart) -> str:
    """The same rows as a file."""
    return csv_text(
        ["plan_id", "client_reference", "version", "starts_on", "review_due_on", "days_early"],
        [
            [
                row.plan_id,
                row.client_reference,
                str(row.version),
                row.starts_on.isoformat(),
                row.review_due_on.isoformat(),
                str(row.days_early),
            ]
            for row in report.rows
        ],
    )
