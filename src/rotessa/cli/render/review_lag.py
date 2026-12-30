"""How late care plan reviews happen, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.review_lag import ReviewLagReport


def review_lag_text(report: ReviewLagReport) -> str:
    """Each review that happened, the day it was due and the days it was late."""
    body = listing(
        report.reviews,
        "No care plan was rewritten in the window.",
        ["Client", "Name", "Due", "Rewritten", "Days late"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.review_due_on.isoformat(),
            row.reviewed_on.isoformat(),
            str(row.days_late),
        ],
    )
    return (
        f"{body}\n  {len(report.reviews)} reviews, {report.late} of them late, "
        f"{report.average_days} days on average"
    )


def review_lag_csv(report: ReviewLagReport) -> str:
    """The same rows as a file, one review each."""
    return csv_text(
        ["client", "name", "review_due", "reviewed_on", "days_late"],
        [
            [
                row.client_reference,
                row.client_name,
                row.review_due_on.isoformat(),
                row.reviewed_on.isoformat(),
                str(row.days_late),
            ]
            for row in report.reviews
        ],
    )
