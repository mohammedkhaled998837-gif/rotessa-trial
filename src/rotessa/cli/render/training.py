"""The training matrix, one cell at a time."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.training import TrainingState
from rotessa.store.records import Training


def training_payload(training: Training) -> dict[str, Any]:
    return {
        "id": training.id,
        "carer_id": training.carer_id,
        "course": str(training.course),
        "completed_on": training.completed_on.isoformat(),
        "expires_on": None if training.expires_on is None else training.expires_on.isoformat(),
        "provider": training.provider,
        "reference": training.reference,
    }


def trainings_text(records: Sequence[Training]) -> str:
    return listing(
        records,
        "No training recorded for that carer.",
        ["Completed", "Course", "Expires", "Provider", "Reference"],
        lambda record: [
            record.completed_on.isoformat(),
            str(record.course),
            "-" if record.expires_on is None else record.expires_on.isoformat(),
            record.provider or "-",
            record.reference or "-",
        ],
    )


def training_state_payload(row: TrainingState) -> dict[str, Any]:
    return {
        "carer": row.carer_reference,
        "carer_name": row.carer_name,
        "course": str(row.course),
        "completed_on": None if row.completed_on is None else row.completed_on.isoformat(),
        "expires_on": None if row.expires_on is None else row.expires_on.isoformat(),
        "days_left": row.days_left,
        "state": row.state,
    }


def training_states_text(rows: Sequence[TrainingState]) -> str:
    return listing(
        rows,
        "Every carer holds every mandatory course.",
        ["Carer", "Course", "Completed", "Expires", "When", "State"],
        lambda row: [
            f"{row.carer_reference} {row.carer_name}".strip(),
            str(row.course),
            "-" if row.completed_on is None else row.completed_on.isoformat(),
            "-" if row.expires_on is None else row.expires_on.isoformat(),
            "no expiry" if row.days_left is None else f"{row.days_left} days",
            row.state,
        ],
    )


def renewals_payload(row: tuple[str, str, str, str]) -> dict[str, Any]:
    reference, name, course, due_on = row
    return {"carer": reference, "carer_name": name, "course": course, "lapses_on": due_on}


def renewals_text(rows: Sequence[tuple[str, str, str, str]]) -> str:
    return listing(
        rows,
        "No certificate lapses inside that window.",
        ["Carer", "Course", "Lapses"],
        lambda row: [f"{row[0]} {row[1]}".strip(), row[2], row[3]],
    )
