"""Risks, late starts, visits with no note, door notes and complaints.

The pages here answer questions about the quality of a visit rather than the
fact of it: it happened, it started on time, and something was written down
about it afterwards.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.complaints import ComplaintAge
from rotessa.domain.reports import ClientGap, LateStart, UnnotedVisit
from rotessa.domain.timeframe import format_clock
from rotessa.store.records import ClientRisk, Complaint


def risk_payload(risk: ClientRisk) -> dict[str, Any]:
    return {
        "id": risk.id,
        "client_id": risk.client_id,
        "kind": str(risk.kind),
        "level": str(risk.level),
        "assessment": risk.assessment,
        "assessed_on": risk.assessed_on.isoformat(),
        "review_due_on": risk.review_due_on.isoformat(),
        "created_by": risk.created_by,
    }


def risks_text(records: Sequence[ClientRisk]) -> str:
    return listing(
        records,
        "No risks on record for that client.",
        ["Kind", "Level", "Assessed", "Review due", "What to do"],
        lambda record: [
            str(record.kind),
            str(record.level),
            record.assessed_on.isoformat(),
            record.review_due_on.isoformat(),
            record.assessment,
        ],
    )


def late_payload(late: LateStart) -> dict[str, Any]:
    return {
        "visit_id": late.visit_id,
        "client": late.client_reference,
        "carer": late.carer_reference,
        "date": late.visit_date.isoformat(),
        "window": late.window,
        "started_at_minute": late.started_at_minute,
        "late_minutes": late.late_minutes,
    }


def late_text(rows: Sequence[LateStart]) -> str:
    return listing(
        rows,
        "No visit started after its window.",
        ["Date", "Client", "Carer", "Window", "Started", "Late"],
        lambda row: [
            row.visit_date.isoformat(),
            row.client_reference,
            row.carer_reference or "-",
            row.window,
            format_clock(row.started_at_minute),
            f"{row.late_minutes} min",
        ],
    )


def unnoted_payload(visit: UnnotedVisit) -> dict[str, Any]:
    return {
        "visit_id": visit.visit_id,
        "client": visit.client_reference,
        "carer": visit.carer_reference,
        "date": visit.visit_date.isoformat(),
        "window": visit.window,
        "minutes_delivered": visit.minutes_delivered,
    }


def unnoted_text(rows: Sequence[UnnotedVisit]) -> str:
    return listing(
        rows,
        "Every completed visit in that period has a note.",
        ["Date", "Client", "Carer", "Window", "Minutes"],
        lambda row: [
            row.visit_date.isoformat(),
            row.client_reference,
            row.carer_reference or "-",
            row.window,
            str(row.minutes_delivered),
        ],
    )


def access_gap_payload(gap: ClientGap) -> dict[str, Any]:
    return {
        "client": gap.client_reference,
        "name": gap.name,
        "has_access": gap.has_access,
        "has_emergency": gap.has_emergency,
    }


def access_gaps_text(rows: Sequence[ClientGap]) -> str:
    return listing(
        rows,
        "Every active client has a door note and an emergency contact.",
        ["Client", "Name", "Door note", "Emergency contact"],
        lambda row: [
            row.client_reference,
            row.name,
            "yes" if row.has_access else "MISSING",
            "yes" if row.has_emergency else "MISSING",
        ],
    )


def complaint_payload(complaint: Complaint) -> dict[str, Any]:
    return {
        "id": complaint.id,
        "reference": complaint.reference,
        "client_id": complaint.client_id,
        "raised_by": complaint.raised_by,
        "received_on": complaint.received_on.isoformat(),
        "summary": complaint.summary,
        "acknowledged_on": (
            None if complaint.acknowledged_on is None else complaint.acknowledged_on.isoformat()
        ),
        "responded_on": (
            None if complaint.responded_on is None else complaint.responded_on.isoformat()
        ),
        "closed_on": None if complaint.closed_on is None else complaint.closed_on.isoformat(),
        "outcome": complaint.outcome,
        "state": str(complaint.state),
    }


def complaints_text(rows: Sequence[Complaint]) -> str:
    return listing(
        rows,
        "No complaints in that period.",
        ["Reference", "Received", "Raised by", "State", "Answered"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            row.raised_by,
            str(row.state),
            "-" if row.responded_on is None else row.responded_on.isoformat(),
        ],
    )


def complaint_age_payload(row: ComplaintAge) -> dict[str, Any]:
    return {
        "reference": row.complaint.reference,
        "raised_by": row.complaint.raised_by,
        "received_on": row.complaint.received_on.isoformat(),
        "state": str(row.complaint.state),
        "days_held": row.days_held,
        "acknowledge_overdue": row.acknowledge_overdue,
        "respond_overdue": row.respond_overdue,
    }


def complaint_ages_text(rows: Sequence[ComplaintAge]) -> str:
    return listing(
        rows,
        "No complaint is open.",
        ["Reference", "Received", "Raised by", "State", "Days", "Late"],
        lambda row: [
            row.complaint.reference,
            row.complaint.received_on.isoformat(),
            row.complaint.raised_by,
            str(row.complaint.state),
            str(row.days_held),
            (
                "answer overdue"
                if row.respond_overdue
                else ("acknowledgement overdue" if row.acknowledge_overdue else "-")
            ),
        ],
    )
