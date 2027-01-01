"""Supervisions with no notes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_no_notes import SupervisionNoNotes


def supervision_no_notes_table(report: SupervisionNoNotes) -> ReportTable:
    """The oldest first."""
    return ReportTable(
        fields=["carer_reference", "carer_name", "kind", "held_on", "supervisor"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.held_on.isoformat(),
                row.supervisor,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Kind", "Held", "Supervisor"],
        empty="Every supervision has notes.",
        total=(
            f"{report.supervisions} supervisions on {report.carers} carers were "
            f"recorded with no notes"
        ),
    )
