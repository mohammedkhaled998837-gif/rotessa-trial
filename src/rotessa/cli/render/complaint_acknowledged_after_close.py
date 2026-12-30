"""Complaints acknowledged after they were closed."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_acknowledged_after_close import (
    AcknowledgedAfterCloseReport,
)


def complaint_acknowledged_after_close_text(report: AcknowledgedAfterCloseReport) -> str:
    """By the day the complaint came in."""
    body = listing(
        report.rows,
        "Every complaint is acknowledged before it is closed.",
        ["Received", "Reference", "Client", "Closed", "Acknowledged", "Days after"],
        lambda row: [
            row.received_on.isoformat(),
            row.reference,
            row.client_reference or "-",
            row.closed_on.isoformat(),
            row.acknowledged_on.isoformat(),
            str(row.days_after),
        ],
    )
    return f"{body}\n  {report.complaints} complaints were acknowledged after they had been closed"


def complaint_acknowledged_after_close_csv(
    report: AcknowledgedAfterCloseReport,
) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "complaint_id",
            "reference",
            "client_reference",
            "received_on",
            "acknowledged_on",
            "closed_on",
        ],
        [
            [
                row.complaint_id,
                row.reference,
                row.client_reference or "",
                row.received_on.isoformat(),
                row.acknowledged_on.isoformat(),
                row.closed_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
