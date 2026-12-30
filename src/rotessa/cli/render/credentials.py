"""Credentials as a person reads them, and as a script does."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.credentials import CredentialState, label
from rotessa.domain.supervision import SupervisionState
from rotessa.store.records import CarerCredential, Supervision


def credential_payload(credential: CarerCredential) -> dict[str, Any]:
    return {
        "id": credential.id,
        "carer_id": credential.carer_id,
        "kind": str(credential.kind),
        "reference": credential.reference,
        "issued_on": credential.issued_on.isoformat(),
        "expires_on": None if credential.expires_on is None else credential.expires_on.isoformat(),
        "note": credential.note,
        "created_by": credential.created_by,
    }


def credentials_text(records: Sequence[CarerCredential]) -> str:
    return listing(
        records,
        "No credentials recorded for that carer.",
        ["Kind", "Reference", "Issued", "Expires"],
        lambda record: [
            label(record.kind),
            record.reference or "-",
            record.issued_on.isoformat(),
            "does not expire" if record.expires_on is None else record.expires_on.isoformat(),
        ],
    )


def outstanding_payload(row: CredentialState) -> dict[str, Any]:
    return {
        "carer": row.carer_reference,
        "carer_name": row.carer_name,
        "kind": str(row.kind),
        "reference": row.reference,
        "expires_on": None if row.expires_on is None else row.expires_on.isoformat(),
        "days_left": row.days_left,
        "state": row.state,
    }


def _days(row: CredentialState) -> str:
    if row.days_left is None:
        return "no record"
    if row.days_left < 0:
        return f"{-row.days_left} days ago"
    if row.days_left == 0:
        return "today"
    return f"in {row.days_left} days"


def outstanding_text(rows: Sequence[CredentialState]) -> str:
    return listing(
        rows,
        "Every clearance is current.",
        ["Carer", "Clearance", "Expires", "When", "State"],
        lambda row: [
            f"{row.carer_reference} {row.carer_name}".strip(),
            label(row.kind),
            "-" if row.expires_on is None else row.expires_on.isoformat(),
            _days(row),
            row.state,
        ],
    )


def supervision_payload(supervision: Supervision) -> dict[str, Any]:
    return {
        "id": supervision.id,
        "carer_id": supervision.carer_id,
        "kind": str(supervision.kind),
        "held_on": supervision.held_on.isoformat(),
        "supervisor": supervision.supervisor,
        "notes": supervision.notes,
        "next_due_on": supervision.next_due_on.isoformat(),
    }


def supervisions_text(records: Sequence[Supervision]) -> str:
    return listing(
        records,
        "No supervision recorded for that carer.",
        ["Held", "Kind", "Supervisor", "Next due"],
        lambda record: [
            record.held_on.isoformat(),
            str(record.kind),
            record.supervisor,
            record.next_due_on.isoformat(),
        ],
    )


def supervision_state_payload(row: SupervisionState) -> dict[str, Any]:
    return {
        "carer": row.carer_reference,
        "carer_name": row.carer_name,
        "kind": str(row.kind),
        "last_held_on": None if row.last_held_on is None else row.last_held_on.isoformat(),
        "next_due_on": None if row.next_due_on is None else row.next_due_on.isoformat(),
        "days_left": row.days_left,
        "state": row.state,
    }


def supervision_states_text(rows: Sequence[SupervisionState]) -> str:
    return listing(
        rows,
        "Every carer is up to date on supervision.",
        ["Carer", "Kind", "Last held", "Next due", "When", "State"],
        lambda row: [
            f"{row.carer_reference} {row.carer_name}".strip(),
            str(row.kind),
            "-" if row.last_held_on is None else row.last_held_on.isoformat(),
            "-" if row.next_due_on is None else row.next_due_on.isoformat(),
            "never" if row.days_left is None else f"{row.days_left} days",
            row.state,
        ],
    )
