"""Supervisions with a next date that runs backwards, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_next_due_early import SupervisionNextDueEarlyReport


def supervision_next_due_early_text(report: SupervisionNextDueEarlyReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every supervision sets its next session after the one it records.",
        ["Carer", "Held", "Kind", "Next due", "Days backwards"],
        lambda row: [
            row.carer_reference,
            row.held_on.isoformat(),
            row.kind,
            row.next_due_on.isoformat(),
            str(row.days_backwards),
        ],
    )
    return (
        f"{body}\n  {report.sessions} of {report.held} supervisions ask for the next session "
        "before the one recorded"
    )


def supervision_next_due_early_csv(report: SupervisionNextDueEarlyReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["supervision_id", "carer_reference", "kind", "held_on", "next_due_on", "days_backwards"],
        [
            [
                row.supervision_id,
                row.carer_reference,
                row.kind,
                row.held_on.isoformat(),
                row.next_due_on.isoformat(),
                str(row.days_backwards),
            ]
            for row in report.rows
        ],
    )
