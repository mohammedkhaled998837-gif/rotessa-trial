"""Supervisions for carers who have left, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_after_carer_left import SupervisionAfterCarerLeftReport


def supervision_after_carer_left_text(report: SupervisionAfterCarerLeftReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every supervision belongs to a carer who is still on the books.",
        ["Carer", "Status", "Held", "Kind", "Supervisor"],
        lambda row: [
            row.carer_reference,
            row.carer_status,
            row.held_on.isoformat(),
            row.kind,
            row.supervisor,
        ],
    )
    return (
        f"{body}\n  {report.sessions} of {report.held} supervisions belong to {report.carers} "
        "carers who have left"
    )


def supervision_after_carer_left_csv(report: SupervisionAfterCarerLeftReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["supervision_id", "carer_reference", "carer_status", "held_on", "kind", "supervisor"],
        [
            [
                row.supervision_id,
                row.carer_reference,
                row.carer_status,
                row.held_on.isoformat(),
                row.kind,
                row.supervisor,
            ]
            for row in report.rows
        ],
    )
