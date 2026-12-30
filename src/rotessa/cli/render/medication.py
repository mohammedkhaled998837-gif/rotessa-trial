"""Medication records and the doses that were due."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.medication import DueDose
from rotessa.domain.timeframe import format_clock
from rotessa.store.records import Medication, MedicationEvent


def medication_payload(medication: Medication) -> dict[str, Any]:
    return {
        "id": medication.id,
        "client_id": medication.client_id,
        "name": medication.name,
        "dose": medication.dose,
        "route": str(medication.route),
        "due_at": format_clock(medication.due_minute),
        "starts_on": medication.starts_on.isoformat(),
        "ends_on": medication.ends_on.isoformat() if medication.ends_on else None,
        "instructions": medication.instructions,
        "status": str(medication.status),
    }


def medications_text(records: Sequence[Medication]) -> str:
    return listing(
        records,
        "No medicines on record.",
        ["Id", "Medicine", "Dose", "Route", "Due", "From", "To", "Status"],
        lambda record: [
            record.id,
            record.name,
            record.dose,
            str(record.route),
            format_clock(record.due_minute),
            record.starts_on.isoformat(),
            record.ends_on.isoformat() if record.ends_on else "-",
            str(record.status),
        ],
    )


def medication_event_payload(event: MedicationEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "medication_id": event.medication_id,
        "client_id": event.client_id,
        "visit_id": event.visit_id,
        "due_on": event.due_on.isoformat(),
        "outcome": str(event.outcome),
        "note": event.note,
        "recorded_by": event.recorded_by,
    }


def medication_events_text(records: Sequence[MedicationEvent]) -> str:
    return listing(
        records,
        "No doses recorded.",
        ["Day", "Medicine", "Outcome", "Visit", "Note"],
        lambda record: [
            record.due_on.isoformat(),
            record.medication_id,
            str(record.outcome),
            record.visit_id or "-",
            record.note or "-",
        ],
    )


def dose_payload(dose: DueDose) -> dict[str, Any]:
    return {
        "medication_id": dose.medication.id,
        "client": dose.client_reference,
        "medicine": dose.medication.name,
        "dose": dose.medication.dose,
        "due_at": format_clock(dose.due_minute),
        "recorded": dose.recorded,
        "outcome": None if dose.outcome is None else str(dose.outcome),
    }


def doses_text(doses: Sequence[DueDose]) -> str:
    return listing(
        doses,
        "No doses due.",
        ["Due", "Client", "Medicine", "Dose", "Answer"],
        lambda dose: [
            format_clock(dose.due_minute),
            dose.client_reference,
            dose.medication.name,
            dose.medication.dose,
            "not recorded" if not dose.recorded else str(dose.outcome),
        ],
    )
