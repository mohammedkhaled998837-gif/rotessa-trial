"""Risk reviews coming up, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.risk_review_due import RiskReviewDue


def _share(value: float | None) -> str:
    """A share of the month's reviews, or a dash for a quiet month."""
    return "-" if value is None else f"{value:.0%}"


def risk_review_due_text(report: RiskReviewDue) -> str:
    """The months of the window and what comes up in each."""
    body = listing(
        report.months,
        "No risk review falls due in the window.",
        ["Month", "Reviews", "High", "Medium", "Low", "Clients", "High share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.reviews),
            str(month.high),
            str(month.medium),
            str(month.low),
            str(month.clients),
            _share(month.high_share),
        ],
    )
    return f"{body}\n  {report.reviews} reviews fall due across the window"


def risk_review_due_csv(report: RiskReviewDue) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "reviews", "high", "medium", "low", "clients", "high_share"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.reviews),
                str(month.high),
                str(month.medium),
                str(month.low),
                str(month.clients),
                "" if month.high_share is None else f"{month.high_share:.3f}",
            ]
            for month in report.months
        ],
    )
