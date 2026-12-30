"""Supervisions with no notes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_no_notes import SupervisionNoNotes


def supervision_no_notes_text(report: SupervisionNoNotes) -> str:
    """The oldest first."""
    body = listing(
        report.rows,
        "Every supervision has notes.",
        ["Carer", "Name", "Kind", "Held", "Supervisor"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.kind,
            row.held_on.isoformat(),
            row.supervisor,
        ],
    )
    return (
        f"{body}\n  {report.supervisions} supervisions on {report.carers} carers were "
        f"recorded with no notes"
    )


def supervision_no_notes_csv(report: SupervisionNoNotes) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "kind", "held_on", "supervisor"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.held_on.isoformat(),
                row.supervisor,
            ]
            for row in report.rows
        ],
    )
