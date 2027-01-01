"""Supervisions for carers who have left, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_after_carer_left import SupervisionAfterCarerLeftReport


def supervision_after_carer_left_table(report: SupervisionAfterCarerLeftReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "supervision_id",
            "carer_reference",
            "carer_status",
            "held_on",
            "kind",
            "supervisor",
        ],
        rows=[
            (
                row.supervision_id,
                row.carer_reference,
                row.carer_status,
                row.held_on.isoformat(),
                row.kind,
                row.supervisor,
            )
            for row in report.rows
        ],
        headings=["Carer", "Status", "Held", "Kind", "Supervisor"],
        empty="Every supervision belongs to a carer who is still on the books.",
        total=(
            f"{report.sessions} of {report.held} supervisions belong to {report.carers} "
            "carers who have left"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.carer_status,
                row.held_on.isoformat(),
                row.kind,
                row.supervisor,
            ]
            for row in report.rows
        ],
    )
