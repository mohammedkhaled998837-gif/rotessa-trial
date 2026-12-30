"""Returned medicine, and the disposal log built from it."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing
from rotessa.domain.returns import DisposalLine
from rotessa.store.records import MedicineReturn


def return_payload(returned: MedicineReturn) -> dict[str, Any]:
    return {
        "id": returned.id,
        "client_id": returned.client_id,
        "medicine": returned.medicine,
        "quantity": returned.quantity,
        "unit": returned.unit,
        "returned_on": returned.returned_on.isoformat(),
        "reason": returned.reason,
        "received_by": returned.received_by,
        "method": str(returned.method),
    }


def returns_text(records: Sequence[MedicineReturn]) -> str:
    return listing(
        records,
        "No medicine has been returned for that client.",
        ["Day", "Medicine", "Quantity", "Method", "Received by"],
        lambda record: [
            record.returned_on.isoformat(),
            record.medicine,
            f"{record.quantity} {record.unit}",
            str(record.method),
            record.received_by,
        ],
    )


def disposal_payload(line: DisposalLine) -> dict[str, Any]:
    return {
        "client": line.client_reference,
        "medicine": line.medicine,
        "quantity": line.quantity,
        "unit": line.unit,
        "returned_on": line.returned_on.isoformat(),
        "method": str(line.method),
        "received_by": line.received_by,
    }


def disposal_text(lines: Sequence[DisposalLine]) -> str:
    return listing(
        lines,
        "Nothing left the building in that period.",
        ["Day", "Client", "Medicine", "Quantity", "Method", "Received by"],
        lambda line: [
            line.returned_on.isoformat(),
            line.client_reference,
            line.medicine,
            f"{line.quantity} {line.unit}",
            str(line.method),
            line.received_by,
        ],
    )
