"""Carers past their next supervision, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_overdue import SupervisionOverdue


def supervision_overdue_table(report: SupervisionOverdue) -> ReportTable:
    """Each carer past their next supervision, the longest wait first."""
    return ReportTable(
        fields=["carer_reference", "last_held_on", "next_due_on", "overdue_days"],
        rows=[
            (
                row.carer_reference,
                row.last_held_on.isoformat(),
                row.next_due_on.isoformat(),
                row.overdue_days,
            )
            for row in report.rows
        ],
        headings=["Carer", "Last held", "Next was due", "Overdue"],
        empty="No carer is past their next supervision as of that day.",
        total=(
            f"{report.carers} carers are past their next supervision as of "
            f"{report.as_of.isoformat()}, the longest by {report.longest_days} days"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.last_held_on.isoformat(),
                row.next_due_on.isoformat(),
                f"{row.overdue_days}d",
            ]
            for row in report.rows
        ],
    )
