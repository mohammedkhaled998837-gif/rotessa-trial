"""Incidents, the actions on them, and the ones still open."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.incidents import OpenIncident
from rotessa.store.records import Incident, IncidentAction


def incident_payload(incident: Incident) -> dict[str, Any]:
    return {
        "id": incident.id,
        "client_id": incident.client_id,
        "visit_id": incident.visit_id,
        "occurred_on": incident.occurred_on.isoformat(),
        "category": str(incident.category),
        "severity": str(incident.severity),
        "summary": incident.summary,
        "action_taken": incident.action_taken,
        "reported_by": incident.reported_by,
        "state": str(incident.state),
        "closed_on": None if incident.closed_on is None else incident.closed_on.isoformat(),
        "closed_by": incident.closed_by,
    }


def incidents_text(records: Sequence[Incident]) -> str:
    return listing(
        records,
        "No incidents in that period.",
        ["Day", "Category", "Severity", "What happened", "Reported by"],
        lambda record: [
            record.occurred_on.isoformat(),
            str(record.category),
            str(record.severity),
            record.summary,
            record.reported_by,
        ],
    )


def incident_action_payload(action: IncidentAction) -> dict[str, Any]:
    return {
        "id": action.id,
        "incident_id": action.incident_id,
        "description": action.description,
        "owner": action.owner,
        "due_on": action.due_on.isoformat(),
        "done_on": None if action.done_on is None else action.done_on.isoformat(),
        "done_by": action.done_by,
    }


def incident_actions_text(rows: Sequence[IncidentAction]) -> str:
    return listing(
        rows,
        "No actions recorded on that incident.",
        ["Due", "Owner", "What will be done", "Done"],
        lambda row: [
            row.due_on.isoformat(),
            row.owner,
            row.description,
            "-" if row.done_on is None else row.done_on.isoformat(),
        ],
    )


def open_incident_payload(row: OpenIncident) -> dict[str, Any]:
    return {
        "incident_id": row.incident_id,
        "client": row.client_reference,
        "category": str(row.category),
        "severity": str(row.severity),
        "occurred_on": row.occurred_on.isoformat(),
        "days_open": row.days_open,
        "actions_open": row.actions_open,
        "actions_overdue": row.actions_overdue,
    }


def open_incidents_text(rows: Sequence[OpenIncident]) -> str:
    return listing(
        rows,
        "No incident is open.",
        ["Opened", "Client", "Category", "Severity", "Days", "Open actions", "Overdue"],
        lambda row: [
            row.occurred_on.isoformat(),
            row.client_reference,
            str(row.category),
            str(row.severity),
            str(row.days_open),
            str(row.actions_open),
            str(row.actions_overdue),
        ],
    )
