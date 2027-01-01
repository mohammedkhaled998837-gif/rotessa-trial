"""What a carer is cleared to do, and whether the clearance still holds.

Two things in this module are worth knowing before reading it.

The first is that a missing record is not the same as an expired one. An agency
that starts using this tool on Monday has carers whose clearances were checked
on paper years ago; refusing every one of them on Monday would take the whole
rota off the road. So a carer with no row is reported as *missing* and left
alone, while a carer whose row has run out is refused, because that is a lapse
the agency can see and act on.

The second is that only the clearances the law turns on block work: a background check
and a right to work. A first-aid certificate that lapsed is worth chasing and
worth reporting, and it is not a reason to leave an elderly client unvisited.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, DuplicateError, InputError, journal, new_id, require_text
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import CarerStatus, CredentialKind
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, CarerCredential

#: The clearances that stop a carer being sent to a client when they lapse.
ASSIGNMENT_BLOCKING: tuple[CredentialKind, ...] = (
    CredentialKind.DBS,
    CredentialKind.RIGHT_TO_WORK,
)

#: Kinds that legitimately have no end date. Everything else must carry one.
KINDS_WITHOUT_EXPIRY = frozenset({CredentialKind.OTHER})

MAX_NOTE_CHARS = 500
DEFAULT_WINDOW_DAYS = 30

_STATE_ORDER = {"expired": 0, "missing": 1, "expiring": 2}


@dataclass(frozen=True, slots=True)
class CredentialState:
    """One clearance and where it stands on the day it was measured."""

    carer_reference: str
    carer_name: str
    kind: CredentialKind
    reference: str
    expires_on: date | None
    days_left: int | None
    state: str


def label(kind: CredentialKind | str) -> str:
    """A kind as a person writes it: ``right to work``, not ``right_to_work``."""
    if kind == CredentialKind.DBS:
        return "background check"
    return str(kind).replace("_", " ")


def record(
    database: Database,
    clock: Clock,
    *,
    carer_id: str,
    kind: CredentialKind,
    issued_on: date,
    actor: str,
    reference: str = "",
    expires_on: date | None = None,
    note: str = "",
) -> CarerCredential:
    """Write one clearance onto a carer's record."""
    carer = carer_store.get(database, carer_id)
    today = clock.today()
    refuse_future(
        issued_on,
        today=today,
        field="issued_on",
        message="that credential is dated in the future",
        hint="record it on or after the day it was issued",
    )
    if expires_on is not None and expires_on <= issued_on:
        raise InputError(
            "the credential expires on or before the day it was issued",
            context={
                "issued_on": issued_on.isoformat(),
                "expires_on": expires_on.isoformat(),
            },
        )
    if expires_on is None and kind not in KINDS_WITHOUT_EXPIRY:
        raise InputError(
            f"a {label(kind)} credential needs the day it expires",
            hint="without an end date nobody can be reminded to renew it",
            context={"field": "expires_on", "kind": str(kind)},
        )
    cleaned_note = require_text(
        note,
        subject="note",
        maximum=MAX_NOTE_CHARS,
        empty_message="a clearance note needs something written in it",
        allow_empty=True,
    )
    for existing in credential_store.for_carer(database, carer.id):
        if existing.kind is kind and existing.issued_on == issued_on:
            raise DuplicateError(
                f"{carer.reference} already has a {label(kind)} credential issued that day",
                hint="a renewal is a new issue date, not a second row on the same day",
                context={"carer": carer.reference, "kind": str(kind)},
            )
    credential = CarerCredential(
        id=new_id("cre", instant=clock.now()),
        carer_id=carer.id,
        kind=kind,
        reference=reference.strip(),
        issued_on=issued_on,
        expires_on=expires_on,
        note=cleaned_note,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        credential_store.insert(database, credential)
        journal(
            database,
            clock,
            actor,
            action="credential.record",
            entity="carer",
            entity_id=carer.id,
            detail={
                "carer": carer.reference,
                "kind": str(kind),
                "issued_on": issued_on.isoformat(),
                "expires_on": "" if expires_on is None else expires_on.isoformat(),
            },
        )
    return credential


def blocking_issue(database: Database, carer: Carer, on: date) -> str | None:
    """Why this carer cannot be sent to a client on this day, or ``None``.

    A carer with no record at all is not refused: the register may simply
    predate the tool. A record that has run out is refused, and the sentence
    says which clearance and which day, so a coordinator can act on it.
    """
    return clearance_issue(credential_store.latest_per_kind(database, carer.id), on)


def clearance_issue(latest: dict[CredentialKind, CarerCredential], on: date) -> str | None:
    for kind in ASSIGNMENT_BLOCKING:
        held = latest.get(kind)
        if held is None or held.expires_on is None:
            continue
        if held.expires_on < on:
            return f"their {label(kind)} clearance lapsed on {held.expires_on.isoformat()}"
    return None


def held_by(database: Database, carer_id: str) -> list[CarerCredential]:
    """Every clearance on one carer, newest first."""
    return credential_store.for_carer(database, carer_id)


def _state(
    carer: Carer,
    kind: CredentialKind,
    held: CarerCredential | None,
    *,
    days_left: int | None,
    state: str,
) -> CredentialState:
    return CredentialState(
        carer_reference=carer.reference,
        carer_name=carer.name,
        kind=kind,
        reference="" if held is None else held.reference,
        expires_on=None if held is None else held.expires_on,
        days_left=days_left,
        state=state,
    )


def outstanding(
    database: Database, *, as_of: date, within_days: int = DEFAULT_WINDOW_DAYS
) -> list[CredentialState]:
    """Everything that needs attention: lapsed, missing, or about to lapse.

    Worst first, because a page read under time pressure should not make the
    reader hunt for the rows that matter.
    """
    if within_days < 0:
        raise InputError(
            "the warning window cannot be negative",
            context={"within_days": str(within_days)},
        )
    rows: list[CredentialState] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        latest = credential_store.latest_per_kind(database, carer.id)
        for kind in ASSIGNMENT_BLOCKING:
            if kind not in latest:
                rows.append(_state(carer, kind, None, days_left=None, state="missing"))
        for kind, held in latest.items():
            if held.expires_on is None:
                continue
            days_left = (held.expires_on - as_of).days
            if days_left < 0:
                rows.append(_state(carer, kind, held, days_left=days_left, state="expired"))
            elif days_left <= within_days:
                rows.append(_state(carer, kind, held, days_left=days_left, state="expiring"))
    rows.sort(
        key=lambda row: (
            _STATE_ORDER[row.state],
            row.days_left if row.days_left is not None else 0,
            row.carer_reference,
            str(row.kind),
        )
    )
    return rows


def count_by_state(rows: list[CredentialState]) -> dict[str, int]:
    """How many rows are in each state, with the states that are absent at zero."""
    tally = {"expired": 0, "missing": 0, "expiring": 0}
    for row in rows:
        tally[row.state] += 1
    return tally
