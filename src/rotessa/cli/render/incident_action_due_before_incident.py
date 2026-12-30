"""Incident actions due before the incident happened."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_action_due_before_incident import ActionDueBeforeIncidentReport


def incident_action_due_before_incident_text(report: ActionDueBeforeIncidentReport) -> str:
    """By the day the action falls due."""
    body = listing(
        report.rows,
        "Every incident action falls due on or after the day the incident happened.",
        ["Due", "Incident day", "Client", "Owner", "Days early"],
        lambda row: [
            row.due_on.isoformat(),
            row.occurred_on.isoformat(),
            row.client_reference,
            row.owner,
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.actions} actions across {report.owners} owners fall due before the "
        "incident they belong to"
    )


def incident_action_due_before_incident_csv(report: ActionDueBeforeIncidentReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["action_id", "incident_id", "client_reference", "occurred_on", "due_on", "owner"],
        [
            [
                row.action_id,
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.due_on.isoformat(),
                row.owner,
            ]
            for row in report.rows
        ],
    )
