"""Incident actions marked done before the incident happened."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_action_done_before_incident import (
    ActionDoneBeforeIncidentReport,
)


def incident_action_done_before_incident_text(report: ActionDoneBeforeIncidentReport) -> str:
    """By the day the action was marked done."""
    body = listing(
        report.rows,
        "Every incident action is marked done on or after the day the incident happened.",
        ["Done", "Incident day", "Client", "Owner", "Days early"],
        lambda row: [
            row.done_on.isoformat(),
            row.occurred_on.isoformat(),
            row.client_reference,
            row.owner,
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.actions} actions across {report.owners} owners were marked done before "
        "the incident they answer"
    )


def incident_action_done_before_incident_csv(
    report: ActionDoneBeforeIncidentReport,
) -> str:
    """The same rows as a file."""
    return csv_text(
        ["action_id", "incident_id", "client_reference", "occurred_on", "done_on", "owner"],
        [
            [
                row.action_id,
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.done_on.isoformat(),
                row.owner,
            ]
            for row in report.rows
        ],
    )
