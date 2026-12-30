"""A complaint, and the clock it runs on.

Two timescales decide whether a complaint was handled properly: it is
acknowledged within three working days, and answered within twenty-eight days of
arriving. The tool does not enforce them by refusing a late acknowledgement,
because an agency that is late should record the truth rather than a fiction;
it reports the lateness instead, and the report is what fails a check.

A complaint can name a client or name nobody. A complaint about how the office
answers the phone is still a complaint, and refusing to record it because no
client is attached would lose the thing an inspector wants to see.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import (
    Clock,
    DuplicateError,
    InputError,
    RuleError,
    journal,
    new_id,
    require_text,
)
from rotessa.errors import NotFoundError
from rotessa.specs.enums import ComplaintState
from rotessa.store import complaints as complaint_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Complaint

ACKNOWLEDGE_DAYS = 3
RESPOND_DAYS = 28
MAX_SUMMARY_CHARS = 2_000


@dataclass(frozen=True, slots=True)
class ComplaintAge:
    """Where one open complaint stands against its timescales."""

    complaint: Complaint
    days_held: int
    acknowledge_overdue: bool
    respond_overdue: bool


def record(
    database: Database,
    clock: Clock,
    *,
    reference: str,
    raised_by: str,
    summary: str,
    received_on: date,
    actor: str,
    client_id: str | None = None,
) -> Complaint:
    """Write a complaint into the record on the day it arrived."""
    cleaned = require_text(
        summary,
        subject="summary",
        maximum=MAX_SUMMARY_CHARS,
        empty_message="a complaint needs a summary of what was said",
    )
    who = require_text(
        raised_by,
        subject="raised_by",
        maximum=200,
        empty_message="a complaint needs the person who raised it",
    )
    cleaned_reference = reference.strip().upper()
    if not cleaned_reference:
        raise InputError("a complaint needs a reference", context={"field": "reference"})
    if received_on > clock.today():
        raise InputError(
            "a complaint cannot arrive in the future",
            context={"received_on": received_on.isoformat()},
        )
    if client_id is not None:
        party_store.get_client(database, client_id)
    if complaint_store.find(database, cleaned_reference) is not None:
        raise DuplicateError(
            f"complaint {cleaned_reference} is already on the record",
            hint="use the reference the letter carries; two complaints cannot share one",
            context={"reference": cleaned_reference},
        )
    complaint = Complaint(
        id=new_id("cmp", instant=clock.now()),
        reference=cleaned_reference,
        client_id=client_id,
        raised_by=who,
        received_on=received_on,
        summary=cleaned,
        acknowledged_on=None,
        responded_on=None,
        closed_on=None,
        outcome="",
        state=ComplaintState.OPEN,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        complaint_store.insert(database, complaint)
        journal(
            database,
            clock,
            actor,
            action="complaint.record",
            entity="complaint",
            entity_id=complaint.id,
            detail={"reference": complaint.reference, "received_on": received_on.isoformat()},
        )
    return complaint


def resolve(database: Database, reference_or_id: str) -> Complaint:
    """A complaint by its reference or its id, whichever the caller has.

    A coordinator holds the letter, which carries the reference; a script holds
    the id the tool printed. Both are the same complaint, so both are accepted
    rather than making one of them run a lookup first.
    """
    found = complaint_store.find(database, reference_or_id)
    if found is not None:
        return found
    try:
        return complaint_store.get(database, reference_or_id)
    except NotFoundError as error:
        raise InputError(
            f"no complaint with the reference {reference_or_id}",
            hint="run 'rotessa complaint list --from --to' to see the references",
            context={"reference": reference_or_id},
        ) from error


def acknowledge(
    database: Database, clock: Clock, *, complaint_id: str, actor: str, on: date | None = None
) -> Complaint:
    """Record that the complaint was acknowledged to the person who raised it."""
    complaint = complaint_store.get(database, complaint_id)
    if complaint.acknowledged_on is not None:
        raise RuleError(
            "that complaint is already acknowledged",
            context={"acknowledged_on": complaint.acknowledged_on.isoformat()},
        )
    day = on or clock.today()
    if day < complaint.received_on:
        raise InputError(
            "an acknowledgement cannot predate the complaint",
            context={"received_on": complaint.received_on.isoformat()},
        )
    updated = _with(
        complaint,
        acknowledged_on=day,
        state=ComplaintState.ACKNOWLEDGED,
    )
    _save(
        database,
        clock,
        actor,
        complaint=updated,
        action="complaint.acknowledge",
        detail={"on": day.isoformat(), "days": str((day - complaint.received_on).days)},
    )
    return complaint_store.get(database, complaint.id)


def respond(
    database: Database,
    clock: Clock,
    *,
    complaint_id: str,
    outcome: str,
    actor: str,
    on: date | None = None,
) -> Complaint:
    """Record the answer that went out, which is what the timescale is about."""
    complaint = complaint_store.get(database, complaint_id)
    if complaint.responded_on is not None:
        raise RuleError(
            "that complaint already has an answer",
            context={"responded_on": complaint.responded_on.isoformat()},
        )
    cleaned = require_text(
        outcome,
        subject="outcome",
        maximum=MAX_SUMMARY_CHARS,
        empty_message="an answer needs to say what the agency found and did",
    )
    day = on or clock.today()
    if day < complaint.received_on:
        raise InputError(
            "an answer cannot predate the complaint",
            context={"received_on": complaint.received_on.isoformat()},
        )
    updated = _with(complaint, responded_on=day, outcome=cleaned, state=ComplaintState.ANSWERED)
    _save(
        database,
        clock,
        actor,
        complaint=updated,
        action="complaint.respond",
        detail={"on": day.isoformat(), "days": str((day - complaint.received_on).days)},
    )
    return complaint_store.get(database, complaint.id)


def close(
    database: Database, clock: Clock, *, complaint_id: str, actor: str, on: date | None = None
) -> Complaint:
    """Close a complaint that has been answered."""
    complaint = complaint_store.get(database, complaint_id)
    if complaint.state is ComplaintState.CLOSED:
        raise RuleError("that complaint is already closed", context={"complaint": complaint.id})
    if complaint.responded_on is None:
        raise RuleError(
            "that complaint has no answer yet",
            hint="record the answer before closing it",
            context={"complaint": complaint.reference},
        )
    day = on or clock.today()
    if day < complaint.received_on:
        raise InputError(
            "a complaint cannot be closed before it was received",
            context={"received_on": complaint.received_on.isoformat()},
        )
    if complaint.responded_on is not None and day < complaint.responded_on:
        raise InputError(
            "a complaint cannot be closed before the answer went out",
            context={"responded_on": complaint.responded_on.isoformat()},
        )
    updated = _with(complaint, closed_on=day, state=ComplaintState.CLOSED)
    _save(
        database,
        clock,
        actor,
        complaint=updated,
        action="complaint.close",
        detail={"on": day.isoformat()},
    )
    return complaint_store.get(database, complaint.id)


def _save(
    database: Database,
    clock: Clock,
    actor: str,
    *,
    complaint: Complaint,
    action: str,
    detail: dict[str, object],
) -> None:
    """Write the complaint's new days and its audit entry in one transaction."""
    with database.transaction():
        complaint_store.save(database, complaint)
        journal(
            database,
            clock,
            actor,
            action=action,
            entity="complaint",
            entity_id=complaint.id,
            detail={"reference": complaint.reference, **detail},
        )


def _with(complaint: Complaint, **changes: object) -> Complaint:
    """A complaint with a few fields changed, without repeating every field."""
    from dataclasses import replace

    return replace(complaint, **changes)  # type: ignore[arg-type]
