"""Medicine that came back: how much, why, and who took it off our hands.

A stopped prescription leaves stock behind, and the agency is responsible for it
until somebody else signs for it. The trail is what an inspection reads: the
medicine, the quantity, the day, the reason, the person who received it and how
it was disposed of.

The record is written once and never edited. A correction is a second row with
its own reason, because a disposal log that can be rewritten is not a log.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, InputError, journal, new_id, require_text
from rotessa.specs.enums import ReturnMethod
from rotessa.store import medication as med_store
from rotessa.store import parties as party_store
from rotessa.store import returns as return_store
from rotessa.store.database import Database
from rotessa.store.records import Client, MedicineReturn

MAX_TEXT_CHARS = 500
MAX_QUANTITY = 100_000


@dataclass(frozen=True, slots=True)
class DisposalLine:
    """One line of the disposal log: what left the building and how."""

    client_reference: str
    medicine: str
    quantity: int
    unit: str
    returned_on: date
    method: ReturnMethod
    received_by: str


def record(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    medicine: str,
    quantity: int,
    returned_on: date,
    reason: str,
    received_by: str,
    method: ReturnMethod,
    actor: str,
    unit: str = "tablets",
    medication_id: str | None = None,
) -> MedicineReturn:
    """Put one return on the trail."""
    client = party_store.get_client(database, client_id)
    cleaned_medicine = require_text(
        medicine,
        subject="medicine",
        maximum=200,
        empty_message="a return needs the medicine that came back",
    )
    cleaned_reason = require_text(
        reason,
        subject="reason",
        maximum=MAX_TEXT_CHARS,
        empty_message="a return needs a reason: stopped, changed, or no longer needed",
    )
    cleaned_receiver = require_text(
        received_by,
        subject="receiver",
        maximum=200,
        empty_message="a return needs the person who took it",
    )
    if quantity < 1:
        raise InputError(
            "a return needs a quantity of at least one",
            context={"quantity": str(quantity)},
        )
    if quantity > MAX_QUANTITY:
        raise InputError(
            f"a quantity above {MAX_QUANTITY} is not a return, it is a stock check",
            context={"quantity": str(quantity)},
        )
    today = clock.today()
    if returned_on > today:
        raise InputError(
            "a return cannot be dated in the future",
            context={"returned_on": returned_on.isoformat(), "today": today.isoformat()},
        )
    if medication_id is not None:
        med_store.get_medication(database, medication_id)
    returned = MedicineReturn(
        id=new_id("ret", instant=clock.now()),
        client_id=client.id,
        medication_id=medication_id,
        medicine=cleaned_medicine,
        quantity=quantity,
        unit=unit.strip() or "tablets",
        returned_on=returned_on,
        reason=cleaned_reason,
        received_by=cleaned_receiver,
        method=method,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        return_store.insert(database, returned)
        journal(
            database,
            clock,
            actor,
            action="medicine.return",
            entity="client",
            entity_id=client.id,
            detail={
                "client": client.reference,
                "medicine": cleaned_medicine,
                "quantity": str(quantity),
                "method": str(method),
            },
        )
    return returned


def for_client(database: Database, client_id: str) -> list[MedicineReturn]:
    """Every return on one client, newest first."""
    party_store.get_client(database, client_id)
    return return_store.for_client(database, client_id)


def disposal_log(database: Database, *, start: date, end: date) -> list[DisposalLine]:
    """What left the building in a period, with the person who signed for it."""
    lines: list[DisposalLine] = []
    for returned in return_store.between(database, start=start, end=end):
        client: Client = party_store.get_client(database, returned.client_id)
        lines.append(
            DisposalLine(
                client_reference=client.reference,
                medicine=returned.medicine,
                quantity=returned.quantity,
                unit=returned.unit,
                returned_on=returned.returned_on,
                method=returned.method,
                received_by=returned.received_by,
            )
        )
    return lines


def by_method(lines: list[DisposalLine]) -> list[tuple[str, int]]:
    """How many returns went each way, most used first."""
    tally: dict[str, int] = {}
    for line in lines:
        tally[str(line.method)] = tally.get(str(line.method), 0) + 1
    return sorted(tally.items(), key=lambda item: (-item[1], item[0]))
