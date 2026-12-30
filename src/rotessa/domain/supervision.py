"""Supervision: the conversation a care worker is entitled to, and its date.

Two things decide whether a workforce is supervised properly. Every carer has a
supervision at a rhythm the agency chose, and the next one is booked rather than
remembered. So the register keeps the day it happened, the day the next falls
due, and who held it.

The rhythm is a default, not a law: a new carer on probation is seen more often,
and a manager who agrees to meet sooner records the date they agreed to. The
report chases what was written down, which is why the next date is a column.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain.base import Clock, DuplicateError, InputError, journal, new_id, require_text
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import CarerStatus, SupervisionKind
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Supervision

#: How long after a supervision the next one falls due, by kind.
DEFAULT_INTERVAL_DAYS: dict[SupervisionKind, int] = {
    SupervisionKind.ONE_TO_ONE: 56,
    SupervisionKind.APPRAISAL: 365,
    SupervisionKind.PROBATION: 28,
    SupervisionKind.SPOT_CHECK: 84,
}

#: Kinds every active carer is expected to have on record.
EXPECTED_KINDS: tuple[SupervisionKind, ...] = (
    SupervisionKind.ONE_TO_ONE,
    SupervisionKind.APPRAISAL,
)

MAX_NOTES_CHARS = 2_000


@dataclass(frozen=True, slots=True)
class SupervisionState:
    """Where one carer stands against their supervision rhythm."""

    carer_reference: str
    carer_name: str
    kind: SupervisionKind
    last_held_on: date | None
    next_due_on: date | None
    days_left: int | None
    state: str


def record(
    database: Database,
    clock: Clock,
    *,
    carer_id: str,
    kind: SupervisionKind,
    held_on: date,
    supervisor: str,
    actor: str,
    notes: str = "",
    next_due_on: date | None = None,
) -> Supervision:
    """Write one supervision into a carer's record."""
    carer = carer_store.get(database, carer_id)
    cleaned_supervisor = require_text(
        supervisor,
        subject="supervisor",
        maximum=200,
        empty_message="a supervision needs the person who held it",
    )
    cleaned_notes = notes.strip()
    if len(cleaned_notes) > MAX_NOTES_CHARS:
        raise InputError(
            f"the notes are longer than {MAX_NOTES_CHARS} characters",
            context={"field": "notes", "length": str(len(cleaned_notes))},
        )
    today = clock.today()
    refuse_future(
        held_on,
        today=today,
        field="held_on",
        message="a supervision cannot be dated in the future",
    )
    due = next_due_on or held_on + timedelta(days=DEFAULT_INTERVAL_DAYS[kind])
    if due <= held_on:
        raise InputError(
            "the next supervision is due on or before the one just held",
            context={"held_on": held_on.isoformat(), "next_due_on": due.isoformat()},
        )
    for existing in supervision_store.for_carer(database, carer.id):
        if existing.kind is kind and existing.held_on == held_on:
            raise DuplicateError(
                f"{carer.reference} already has a {kind} supervision from that day",
                hint="a second conversation is a new date, not a second row on the same one",
                context={"carer": carer.reference, "kind": str(kind)},
            )
    supervision = Supervision(
        id=new_id("sup", instant=clock.now()),
        carer_id=carer.id,
        kind=kind,
        held_on=held_on,
        supervisor=cleaned_supervisor,
        notes=cleaned_notes,
        next_due_on=due,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        supervision_store.insert(database, supervision)
        journal(
            database,
            clock,
            actor,
            action="supervision.record",
            entity="carer",
            entity_id=carer.id,
            detail={
                "carer": carer.reference,
                "kind": str(kind),
                "held_on": held_on.isoformat(),
                "next_due_on": due.isoformat(),
            },
        )
    return supervision


def held_by(database: Database, carer_id: str) -> list[Supervision]:
    """Every supervision on one carer, newest first."""
    carer_store.get(database, carer_id)
    return supervision_store.for_carer(database, carer_id)


def outstanding(database: Database, *, as_of: date) -> list[SupervisionState]:
    """Every active carer and what is due about their supervision.

    A carer with nothing on record is reported as missing rather than refused,
    for the same reason a clearance is: the agency adopting the tool has a paper
    file, and the report is how the file gets typed in.
    """
    rows: list[SupervisionState] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        latest = supervision_store.latest_per_kind(database, carer.id)
        for kind in EXPECTED_KINDS:
            held = latest.get(kind)
            rows.append(_state(carer, kind, held, as_of=as_of))
    rows.sort(key=lambda row: (_STATE_ORDER[row.state], row.days_left or 0, row.carer_reference))
    return rows


_STATE_ORDER = {"missing": 0, "overdue": 1, "due": 2}


def _state(
    carer: Carer, kind: SupervisionKind, held: Supervision | None, *, as_of: date
) -> SupervisionState:
    if held is None:
        return SupervisionState(
            carer_reference=carer.reference,
            carer_name=carer.name,
            kind=kind,
            last_held_on=None,
            next_due_on=None,
            days_left=None,
            state="missing",
        )
    days_left = (held.next_due_on - as_of).days
    state = "overdue" if days_left < 0 else "due"
    return SupervisionState(
        carer_reference=carer.reference,
        carer_name=carer.name,
        kind=kind,
        last_held_on=held.held_on,
        next_due_on=held.next_due_on,
        days_left=days_left,
        state=state,
    )


def needs_attention(
    database: Database, *, as_of: date, within_days: int = 14
) -> list[SupervisionState]:
    """What is missing or overdue, or falls due inside the warning window."""
    if within_days < 0:
        raise InputError(
            "the warning window cannot be negative",
            context={"within_days": str(within_days)},
        )
    return [
        row
        for row in outstanding(database, as_of=as_of)
        if row.state != "due" or (row.days_left is not None and row.days_left <= within_days)
    ]
