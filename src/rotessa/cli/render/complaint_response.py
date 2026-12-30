"""How quickly complaints were answered, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_response import ComplaintResponse


def _days(value: float | None) -> str:
    """A mean in days, or a dash when nothing reached that step."""
    return "-" if value is None else f"{value:.1f}"


def complaint_response_text(report: ComplaintResponse) -> str:
    """The months of the window and the pace of each."""
    body = listing(
        report.months,
        "No complaints were received in the window.",
        [
            "Month",
            "Received",
            "Acknowledged",
            "Answered",
            "Closed",
            "Days to ack",
            "Days to answer",
        ],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.received),
            str(month.acknowledged),
            str(month.responded),
            str(month.closed),
            _days(month.mean_acknowledge_days),
            _days(month.mean_respond_days),
        ],
    )
    return (
        f"{body}\n  {report.received} complaints received in the window, "
        f"{report.unanswered} still unanswered"
    )


def complaint_response_csv(report: ComplaintResponse) -> str:
    """The same months as a file."""
    return csv_text(
        [
            "month",
            "received",
            "acknowledged",
            "responded",
            "closed",
            "mean_acknowledge_days",
            "mean_respond_days",
            "mean_close_days",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.received),
                str(month.acknowledged),
                str(month.responded),
                str(month.closed),
                "" if month.mean_acknowledge_days is None else f"{month.mean_acknowledge_days:.1f}",
                "" if month.mean_respond_days is None else f"{month.mean_respond_days:.1f}",
                "" if month.mean_close_days is None else f"{month.mean_close_days:.1f}",
            ]
            for month in report.months
        ],
    )
