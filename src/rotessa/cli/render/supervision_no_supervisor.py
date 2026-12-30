"""Supervisions with nobody named, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_no_supervisor import SupervisionNoSupervisor


def supervision_no_supervisor_text(report: SupervisionNoSupervisor) -> str:
    """The earliest held first."""
    body = listing(
        report.rows,
        "Every supervision names who held it.",
        ["Carer", "Held", "Kind", "Next due"],
        lambda row: [
            row.carer_reference,
            row.held_on.isoformat(),
            row.kind,
            row.next_due_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.sessions} of {report.held} supervisions name no supervisor "
        f"({report.share}%)"
    )


def supervision_no_supervisor_csv(report: SupervisionNoSupervisor) -> str:
    """The same rows as a file."""
    return csv_text(
        ["supervision_id", "carer_reference", "held_on", "kind", "next_due_on"],
        [
            [
                row.supervision_id,
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                row.next_due_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
