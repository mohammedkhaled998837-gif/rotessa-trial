"""A carer's absence, and the conversation that has to happen before they return.

Two facts decide whether an agency handled sickness properly. How long the carer
was away, and whether anybody sat down with them before they came back. The
second is the one that goes missing, so the tool refuses to close a long absence
without it: the interview is a dated row with a name against it, not a note in
somebody's diary.

The threshold is short-term absence practice: a week or more away needs a
return-to-work conversation. Anything shorter is recorded, because a pattern of
short absences is its own warning sign, and it is reported rather than chased.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain.base import Clock, DuplicateError, InputError, journal, new_id, require_text
from rotessa.specs.enums import AbsenceKind, CarerStatus
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Absence, Carer

#: An absence this long cannot be closed without a return-to-work interview.
RETURN_INTERVIEW_DAYS = 7

#: How many separate absences in a year make a pattern worth reporting.
PATTERN_COUNT = 3
PATTERN_WINDOW_DAYS = 365

MAX_REASON_CHARS = 500


@dataclass(frozen=True, slots=True)
class AbsenceState:
    """Where one carer stands: away now, owed an interview, or absent too often."""

    carer_reference: str
    carer_name: str
    absence_id: str
    kind: AbsenceKind
    starts_on: date
    ends_on: date | None
    days: int
    state: str
    return_to_work_on: date | None


def record(
    database: Database,
    clock: Clock,
    *,
    carer_id: str,
    kind: AbsenceKind,
    starts_on: date,
    actor: str,
    reason: str = "",
    ends_on: date | None = None,
) -> Absence:
    """Put a carer's absence on the record, open until it is closed."""
    carer = carer_store.get(database, carer_id)
    cleaned = reason.strip()
    if len(cleaned) > MAX_REASON_CHARS:
        raise InputError(
            f"the reason is longer than {MAX_REASON_CHARS} characters",
            context={"field": "reason", "length": str(len(cleaned))},
        )
    today = clock.today()
    if starts_on > today:
        raise InputError(
            "an absence cannot start in the future",
            context={"starts_on": starts_on.isoformat(), "today": today.isoformat()},
        )
    if ends_on is not None:
        if ends_on < starts_on:
            raise InputError(
                "the absence ends before it starts",
                context={"starts_on": starts_on.isoformat(), "ends_on": ends_on.isoformat()},
            )
        if ends_on > today:
            raise InputError(
                "an absence cannot end in the future",
                context={"ends_on": ends_on.isoformat(), "today": today.isoformat()},
            )
    for existing in absence_store.for_carer(database, carer.id):
        if existing.starts_on == starts_on:
            raise DuplicateError(
                f"{carer.reference} is already recorded as absent from that day",
                hint="one absence per start date: close it and record a new one if it recurred",
                context={"carer": carer.reference, "starts_on": starts_on.isoformat()},
            )
    absence = Absence(
        id=new_id("abs", instant=clock.now()),
        carer_id=carer.id,
        kind=kind,
        starts_on=starts_on,
        ends_on=ends_on,
        reason=cleaned,
        return_to_work_on=None,
        interviewed_by="",
        interview_notes="",
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        absence_store.insert(database, absence)
        journal(
            database,
            clock,
            actor,
            action="absence.record",
            entity="carer",
            entity_id=carer.id,
            detail={
                "carer": carer.reference,
                "kind": str(kind),
                "starts_on": starts_on.isoformat(),
                "ends_on": "" if ends_on is None else ends_on.isoformat(),
            },
        )
    return absence


def close(
    database: Database,
    clock: Clock,
    *,
    absence_id: str,
    ended_on: date,
    actor: str,
    interviewed_on: date | None = None,
    interviewed_by: str = "",
    notes: str = "",
) -> Absence:
    """Close an absence, and record the return-to-work conversation on it.

    A long absence cannot be closed without one: that is the whole point of the
    register, so the refusal names the day and the person it is missing.
    """
    absence = absence_store.get(database, absence_id)
    if absence is None:
        raise InputError("no absence with that id", context={"absence": absence_id})
    carer = carer_store.get(database, absence.carer_id)
    if absence.ends_on is not None:
        raise InputError(
            "that absence is already closed",
            hint="record a new absence rather than reopening a closed one",
            context={"absence": absence.id, "ends_on": absence.ends_on.isoformat()},
        )
    today = clock.today()
    if ended_on < absence.starts_on:
        raise InputError(
            "the absence ends before it starts",
            context={"starts_on": absence.starts_on.isoformat(), "ends_on": ended_on.isoformat()},
        )
    if ended_on > today:
        raise InputError(
            "an absence cannot end in the future",
            context={"ends_on": ended_on.isoformat(), "today": today.isoformat()},
        )
    days = (ended_on - absence.starts_on).days + 1
    interviewer = interviewed_by.strip()
    if days >= RETURN_INTERVIEW_DAYS and interviewed_on is None:
        raise InputError(
            f"{carer.reference} was away {days} days, so it needs a return-to-work interview",
            hint="record it with --interviewed-on and --interviewed-by, or leave the absence open",
            context={"absence": absence.id, "days": str(days)},
        )
    if interviewed_on is not None:
        interviewer = _interview_day(absence, interviewed_on, interviewed_by, today=today)
    return _save_interview(
        database,
        clock,
        absence,
        carer,
        ended_on=ended_on,
        interviewed_on=interviewed_on,
        interviewer=interviewer,
        notes=notes,
        action="absence.close",
        detail={"ended_on": ended_on.isoformat(), "days": str(days)},
        actor=actor,
    )


def interview(
    database: Database,
    clock: Clock,
    *,
    absence_id: str,
    interviewed_on: date,
    interviewed_by: str,
    actor: str,
    notes: str = "",
) -> Absence:
    """Record the return-to-work conversation on an absence entered with its dates.

    An absence typed in from a paper file arrives already closed, and the
    interview often happens after the return. Refusing to record it then would
    leave the register permanently unable to say the conversation happened.
    """
    absence = absence_store.get(database, absence_id)
    if absence is None:
        raise InputError("no absence with that id", context={"absence": absence_id})
    carer = carer_store.get(database, absence.carer_id)
    if absence.is_open:
        raise InputError(
            "that carer is still away",
            hint="close the absence when they are back, and record the interview with it",
            context={"absence": absence.id},
        )
    if absence.return_to_work_on is not None:
        raise DuplicateError(
            f"that absence already records a return-to-work interview from "
            f"{absence.return_to_work_on.isoformat()}",
            hint="a second conversation is a note on the carer, not a second interview",
            context={"absence": absence.id},
        )
    interviewer = _interview_day(absence, interviewed_on, interviewed_by, today=clock.today())
    return _save_interview(
        database,
        clock,
        absence,
        carer,
        ended_on=absence.ends_on,
        interviewed_on=interviewed_on,
        interviewer=interviewer,
        notes=notes,
        action="absence.interview",
        detail={"return_to_work_on": interviewed_on.isoformat()},
        actor=actor,
    )


def _interview_day(
    absence: Absence, interviewed_on: date, interviewed_by: str, *, today: date
) -> str:
    """Check the day a return-to-work conversation happened and who held it."""
    if interviewed_on > today:
        raise InputError(
            "the interview cannot be dated in the future",
            context={"interviewed_on": interviewed_on.isoformat(), "today": today.isoformat()},
        )
    if interviewed_on < absence.starts_on:
        raise InputError(
            "the interview cannot predate the absence",
            context={"interviewed_on": interviewed_on.isoformat()},
        )
    return require_text(
        interviewed_by,
        subject="interviewer",
        maximum=200,
        empty_message="a return-to-work interview needs the person who held it",
    )


def _save_interview(
    database: Database,
    clock: Clock,
    absence: Absence,
    carer: Carer,
    *,
    ended_on: date | None,
    interviewed_on: date | None,
    interviewer: str,
    notes: str,
    action: str,
    detail: dict[str, str],
    actor: str,
) -> Absence:
    """Write the closed absence and its interview, and journal the change once."""
    updated = Absence(
        id=absence.id,
        carer_id=absence.carer_id,
        kind=absence.kind,
        starts_on=absence.starts_on,
        ends_on=ended_on,
        reason=absence.reason,
        return_to_work_on=interviewed_on,
        interviewed_by=interviewer,
        interview_notes=notes.strip(),
        created_at=absence.created_at,
        created_by=absence.created_by,
    )
    with database.transaction():
        absence_store.update(database, updated)
        journal(
            database,
            clock,
            actor,
            action=action,
            entity="carer",
            entity_id=carer.id,
            detail={"carer": carer.reference, **detail},
        )
    return updated


def for_carer(database: Database, carer_id: str) -> list[Absence]:
    """Every absence on one carer, newest first."""
    carer_store.get(database, carer_id)
    return absence_store.for_carer(database, carer_id)


def outstanding(database: Database, *, as_of: date) -> list[AbsenceState]:
    """Carers away today, absences waiting on an interview, and repeat absence."""
    rows: list[AbsenceState] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        held = absence_store.for_carer(database, carer.id)
        for absence in held:
            rows.extend(_states_for(carer, absence, held=held, as_of=as_of))
    rows.sort(key=lambda row: (_ORDER[row.state], -row.days, row.carer_reference))
    return rows


_ORDER = {"away": 0, "interview_due": 1, "pattern": 2}


def _states_for(
    carer: Carer, absence: Absence, *, held: list[Absence], as_of: date
) -> list[AbsenceState]:
    if absence.is_open:
        return [_state(carer, absence, days=absence.days(as_of=as_of), state="away")]
    if absence.return_to_work_on is None and absence.days(as_of=as_of) >= RETURN_INTERVIEW_DAYS:
        return [
            _state(
                carer,
                absence,
                days=absence.days(as_of=as_of),
                state="interview_due",
            )
        ]
    window_start = as_of - timedelta(days=PATTERN_WINDOW_DAYS)
    recent = [item for item in held if item.starts_on >= window_start]
    if len(recent) >= PATTERN_COUNT and absence is recent[0]:
        return [_state(carer, absence, days=absence.days(as_of=as_of), state="pattern")]
    return []


def _state(carer: Carer, absence: Absence, *, days: int, state: str) -> AbsenceState:
    return AbsenceState(
        carer_reference=carer.reference,
        carer_name=carer.name,
        absence_id=absence.id,
        kind=absence.kind,
        starts_on=absence.starts_on,
        ends_on=absence.ends_on,
        days=days,
        state=state,
        return_to_work_on=absence.return_to_work_on,
    )
