"""How long a complaint takes to answer and to close, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_lag import ComplaintLagReport


def _days(days: int | None) -> str:
    """A step that has not happened is a dash rather than a zero."""
    return "-" if days is None else str(days)


def complaint_lag_text(report: ComplaintLagReport) -> str:
    """Each complaint's days at each step, the slowest to close first."""
    body = listing(
        report.rows,
        "No complaints were received in the window.",
        ["Complaint", "Received", "Acknowledged", "Answered", "Closed", "Outcome"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            _days(row.acknowledged_days),
            _days(row.responded_days),
            _days(row.closed_days),
            row.outcome or "-",
        ],
    )
    return (
        f"{body}\n  medians: acknowledged {_days(report.acknowledged_median_days)} days, "
        f"answered {_days(report.responded_median_days)} days, "
        f"closed {_days(report.closed_median_days)} days "
        f"across {len(report.closed)} finished complaints"
    )


def complaint_lag_csv(report: ComplaintLagReport) -> str:
    """The same rows as a file, one complaint each."""
    return csv_text(
        [
            "reference",
            "received_on",
            "outcome",
            "state",
            "acknowledged_days",
            "responded_days",
            "closed_days",
        ],
        [
            [
                row.reference,
                row.received_on.isoformat(),
                row.outcome,
                row.state,
                "" if row.acknowledged_days is None else str(row.acknowledged_days),
                "" if row.responded_days is None else str(row.responded_days),
                "" if row.closed_days is None else str(row.closed_days),
            ]
            for row in report.rows
        ],
    )
