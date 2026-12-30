"""Late complaints, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_late import ComplaintLate


def _share(value: float | None) -> str:
    """A share of the answered complaints, or a dash when nothing was answered."""
    return "-" if value is None else f"{value:.0%}"


def complaint_late_text(report: ComplaintLate) -> str:
    """Every complaint answered past the target, the worst first."""
    body = listing(
        report.rows,
        f"No complaint took more than {report.target_days} days to answer.",
        ["Complaint", "Received", "Answered", "Days taken", "Over"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            row.answered_on.isoformat(),
            str(row.days_taken),
            f"{row.days_over}d",
        ],
    )
    return (
        f"{body}\n  {report.late} of {report.answered} answered complaints came past "
        f"{report.target_days} days ({_share(report.share)}), the worst by "
        f"{report.worst_days_over} days"
    )


def complaint_late_csv(report: ComplaintLate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "received_on", "answered_on", "days_taken", "days_over"],
        [
            [
                row.reference,
                row.received_on.isoformat(),
                row.answered_on.isoformat(),
                str(row.days_taken),
                str(row.days_over),
            ]
            for row in report.rows
        ],
    )
