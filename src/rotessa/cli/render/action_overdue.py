"""Overdue incident actions, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.action_overdue import ActionOverdue


def action_overdue_table(report: ActionOverdue) -> ReportTable:
    """Every overdue action, the longest overdue first."""
    return ReportTable(
        fields=["action_id", "incident_id", "client_reference", "owner", "due_on", "overdue_days"],
        rows=[
            (
                row.action_id,
                row.incident_id,
                row.client_reference,
                row.owner,
                row.due_on.isoformat(),
                row.overdue_days,
            )
            for row in report.rows
        ],
        headings=["Action", "Client", "Owner", "Was due", "Overdue"],
        empty="No promised action is past its day as of that day.",
        total=(
            f"{report.actions} actions are past their day for {report.owners} owners as of "
            f"{report.as_of.isoformat()}, the oldest by {report.oldest_days} days"
        ),
        display_rows=[
            [
                row.action_id,
                row.client_reference,
                row.owner,
                row.due_on.isoformat(),
                f"{row.overdue_days}d",
            ]
            for row in report.rows
        ],
    )
