"""Supervisions with a next date that runs backwards, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_next_due_early import SupervisionNextDueEarlyReport


def supervision_next_due_early_table(report: SupervisionNextDueEarlyReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "supervision_id",
            "carer_reference",
            "kind",
            "held_on",
            "next_due_on",
            "days_backwards",
        ],
        rows=[
            (
                row.supervision_id,
                row.carer_reference,
                row.kind,
                row.held_on.isoformat(),
                row.next_due_on.isoformat(),
                row.days_backwards,
            )
            for row in report.rows
        ],
        headings=["Carer", "Held", "Kind", "Next due", "Days backwards"],
        empty="Every supervision sets its next session after the one it records.",
        total=(
            f"{report.sessions} of {report.held} supervisions ask for the next session "
            "before the one recorded"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                row.next_due_on.isoformat(),
                str(row.days_backwards),
            ]
            for row in report.rows
        ],
    )
