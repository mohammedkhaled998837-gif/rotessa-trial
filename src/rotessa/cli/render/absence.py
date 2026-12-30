"""Absences, and the return-to-work conversation that closes them."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.absence import AbsenceState
from rotessa.store.records import Absence


def absence_payload(absence: Absence) -> dict[str, Any]:
    return {
        "id": absence.id,
        "carer_id": absence.carer_id,
        "kind": str(absence.kind),
        "starts_on": absence.starts_on.isoformat(),
        "ends_on": None if absence.ends_on is None else absence.ends_on.isoformat(),
        "reason": absence.reason,
        "return_to_work_on": (
            None if absence.return_to_work_on is None else absence.return_to_work_on.isoformat()
        ),
        "interviewed_by": absence.interviewed_by,
        "interview_notes": absence.interview_notes,
    }


def absences_text(records: Sequence[Absence]) -> str:
    return listing(
        records,
        "No absences recorded for that carer.",
        ["From", "To", "Kind", "Days", "Interview"],
        lambda record: [
            record.starts_on.isoformat(),
            "still away" if record.ends_on is None else record.ends_on.isoformat(),
            str(record.kind),
            str(record.days(as_of=record.ends_on or record.starts_on)),
            "-" if record.return_to_work_on is None else record.return_to_work_on.isoformat(),
        ],
    )


def absence_state_payload(row: AbsenceState) -> dict[str, Any]:
    return {
        "carer": row.carer_reference,
        "carer_name": row.carer_name,
        "absence_id": row.absence_id,
        "kind": str(row.kind),
        "starts_on": row.starts_on.isoformat(),
        "ends_on": None if row.ends_on is None else row.ends_on.isoformat(),
        "days": row.days,
        "state": row.state,
        "return_to_work_on": (
            None if row.return_to_work_on is None else row.return_to_work_on.isoformat()
        ),
    }


def absence_states_text(rows: Sequence[AbsenceState]) -> str:
    return listing(
        rows,
        "Nobody is away and nothing is waiting on an interview.",
        ["Carer", "Kind", "From", "To", "Days", "State"],
        lambda row: [
            f"{row.carer_reference} {row.carer_name}".strip(),
            str(row.kind),
            row.starts_on.isoformat(),
            "still away" if row.ends_on is None else row.ends_on.isoformat(),
            str(row.days),
            row.state,
        ],
    )
