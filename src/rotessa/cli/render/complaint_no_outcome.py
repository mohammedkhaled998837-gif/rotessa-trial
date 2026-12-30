"""Closed complaints with no outcome, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_no_outcome import ComplaintNoOutcome


def complaint_no_outcome_text(report: ComplaintNoOutcome) -> str:
    """The earliest received first."""
    body = listing(
        report.rows,
        "Every closed complaint says how it ended.",
        ["Complaint", "Client", "Received", "Closed"],
        lambda row: [
            row.reference,
            row.client_reference,
            row.received_on.isoformat(),
            row.closed_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.complaints} of {report.closed} closed complaints "
        f"say nothing about how they ended ({report.share}%)"
    )


def complaint_no_outcome_csv(report: ComplaintNoOutcome) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "client_reference", "received_on", "closed_on"],
        [
            [
                row.reference,
                row.client_reference,
                row.received_on.isoformat(),
                row.closed_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
