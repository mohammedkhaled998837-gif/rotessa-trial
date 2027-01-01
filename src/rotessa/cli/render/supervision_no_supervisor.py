"""Supervisions with nobody named, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_no_supervisor import SupervisionNoSupervisor


def supervision_no_supervisor_table(report: SupervisionNoSupervisor) -> ReportTable:
    """The earliest held first."""
    return ReportTable(
        fields=["supervision_id", "carer_reference", "held_on", "kind", "next_due_on"],
        rows=[
            (
                row.supervision_id,
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                row.next_due_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Carer", "Held", "Kind", "Next due"],
        empty="Every supervision names who held it.",
        total=(
            f"{report.sessions} of {report.held} supervisions name no supervisor ({report.share}%)"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                row.next_due_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
