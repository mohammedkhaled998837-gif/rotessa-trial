"""Complaints about clients who have left, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_after_client_left import ComplaintAfterClientLeftReport


def complaint_after_client_left_text(report: ComplaintAfterClientLeftReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every complaint is about a client whose care is running.",
        ["Complaint", "Client", "Status", "Received", "State"],
        lambda row: [
            row.reference,
            row.client_reference,
            row.client_status,
            row.received_on.isoformat(),
            row.state,
        ],
    )
    return (
        f"{body}\n  {report.complaints} of {report.received} complaints are about clients whose "
        "care has ended"
    )


def complaint_after_client_left_csv(report: ComplaintAfterClientLeftReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "client_reference", "client_status", "received_on", "state", "outcome"],
        [
            [
                row.reference,
                row.client_reference,
                row.client_status,
                row.received_on.isoformat(),
                row.state,
                row.outcome,
            ]
            for row in report.rows
        ],
    )
