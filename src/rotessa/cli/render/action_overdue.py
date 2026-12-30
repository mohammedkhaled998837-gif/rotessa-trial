"""Overdue incident actions, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.action_overdue import ActionOverdue


def action_overdue_text(report: ActionOverdue) -> str:
    """Every overdue action, the longest overdue first."""
    body = listing(
        report.rows,
        "No promised action is past its day as of that day.",
        ["Action", "Client", "Owner", "Was due", "Overdue"],
        lambda row: [
            row.action_id,
            row.client_reference,
            row.owner,
            row.due_on.isoformat(),
            f"{row.overdue_days}d",
        ],
    )
    return (
        f"{body}\n  {report.actions} actions are past their day for {report.owners} owners as of "
        f"{report.as_of.isoformat()}, the oldest by {report.oldest_days} days"
    )


def action_overdue_csv(report: ActionOverdue) -> str:
    """The same rows as a file."""
    return csv_text(
        ["action_id", "incident_id", "client_reference", "owner", "due_on", "overdue_days"],
        [
            [
                row.action_id,
                row.incident_id,
                row.client_reference,
                row.owner,
                row.due_on.isoformat(),
                str(row.overdue_days),
            ]
            for row in report.rows
        ],
    )
