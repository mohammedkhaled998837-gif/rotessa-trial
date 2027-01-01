"""Filling the rota: who can take this visit, and refusing when nobody can.

Four constraints decide an assignment, and all four are checked before a visit
is written:

* the carer must hold the skill the visit requires;
* they must not be on leave that day;
* they must not already be in a visit that overlaps the window;
* they must stay inside their contracted minutes for the week.

The fourth is the one agencies get wrong, because it needs the minutes already
committed that week rather than a running total somebody has to remember to
update. It is read from the diary each time, so it cannot drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, RuleError, journal
from rotessa.domain.carers import WEEKDAY_NAMES
from rotessa.domain.continuity import travel_conflict, travel_gap, usual_carer
from rotessa.domain.coverage_guards import (
    day_off_reason,
    refuse_contracted_hours,
    refuse_unassignable_client,
    refuse_unavailable_carer,
)
from rotessa.domain.credentials import blocking_issue, clearance_issue
from rotessa.domain.parties import require_carer
from rotessa.domain.pauses import covering as pause_covering
from rotessa.domain.risks import required_skill as risk_skill
from rotessa.domain.timeframe import Window, week_bounds
from rotessa.domain.training import course_for, course_issue
from rotessa.domain.training import requirement as training_requirement
from rotessa.errors import ConflictError
from rotessa.specs.enums import CarerStatus, VisitState
from rotessa.specs.transitions import VISIT_MOVES, require_transition
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store import parties as party_store
from rotessa.store import trainings as training_store
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Carer, Visit


@dataclass(frozen=True, slots=True)
class Refusal:
    """Why one carer cannot take a visit.

    ``cause`` is the short code behind the sentence, so a report can count the
    reasons instead of reading English back out of them.
    """

    carer_reference: str
    reason: str
    cause: str = "other"


@dataclass(frozen=True, slots=True)
class Shortfall:
    """One uncovered visit, and the single reason that explains it best."""

    visit_id: str
    client_reference: str
    visit_date: date
    window: str
    cause: str
    reason: str
    refused_carers: int


@dataclass(frozen=True, slots=True)
class Candidate:
    """A carer who can take the visit, with the minutes they would be at."""

    carer: Carer
    minutes_after: int

    @property
    def headroom(self) -> int:
        return self.carer.contracted_minutes_per_week - self.minutes_after


def _window(visit: Visit) -> Window:
    return Window(visit.window_start_minute, visit.window_end_minute)


def _carer_busy(
    database: Database,
    *,
    carer_id: str,
    day_on: date,
    window: Window,
    exclude_visit_id: str | None = None,
) -> bool:
    """Whether the carer is already in an overlapping visit that day.

    The visit being placed is excluded: a visit can be re-covered, and a visit
    cannot be in its own way.
    """
    diary = visit_store.carer_day(database, carer_id=carer_id, day_on=day_on)
    return _overlaps(diary, window, exclude_visit_id)


def _overlaps(diary: list[Visit], window: Window, exclude_visit_id: str | None) -> bool:
    for existing in diary:
        if existing.id == exclude_visit_id:
            continue
        if _window(existing).overlaps(window):
            return True
    return False


def candidates(database: Database, visit: Visit) -> tuple[list[Candidate], list[Refusal]]:
    """Every active carer, split into those who can take the visit and those who cannot.

    Returning the refusals as well as the candidates is what lets the tool say
    *why* a visit is uncovered instead of only that it is.
    """
    window = _window(visit)
    # A high handling risk on the client is a skill requirement on every visit
    # to them, so it is read from the register instead of repeated on each line.
    needed = visit.required_skill or risk_skill(database, visit.client_id)
    suspended = pause_covering(database, client_id=visit.client_id, day_on=visit.visit_date)
    week_start, week_end = week_bounds(visit.visit_date)
    committed = visit_store.committed_minutes_by_carer(database, start=week_start, end=week_end)
    available: list[Candidate] = []
    refused: list[Refusal] = []
    if suspended is not None:
        # Nobody can take a visit that should not exist: the client's care is
        # paused, and saying so is more useful than naming every carer's reason.
        return [], [
            Refusal(
                "-",
                f"care is paused until {suspended.ends_on.isoformat()}: {suspended.reason}",
                "paused",
            )
        ]
    day = visit.visit_date
    skilled = (
        set(carer_store.carers_with_skill(database, needed, exact=True))
        if needed is not None
        else set()
    )
    course = course_for(needed)
    trained = training_store.latest_for_course(database, course) if course is not None else {}
    credentials = credential_store.latest_by_carer(database)
    leave = carer_store.unavailable_between(database, start=day, end=day)
    patterns = carer_store.pattern_notes(database, day.weekday())
    diaries = visit_store.diaries_on(database, day)
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        if needed is not None and carer.id not in skilled:
            refused.append(Refusal(carer.reference, f"lacks the skill {needed}", "skill"))
            continue
        if course is not None:
            unproven = course_issue(course, trained.get(carer.id), day)
            if unproven is not None:
                refused.append(Refusal(carer.reference, unproven, "training"))
                continue
        lapse = clearance_issue(credentials.get(carer.id, {}), day)
        if lapse is not None:
            refused.append(Refusal(carer.reference, lapse, "clearance"))
            continue
        leave_reason = day_off_reason(
            leave.get(carer.id, []), day.weekday(), patterns.get(carer.id)
        )
        if leave_reason is not None:
            refused.append(Refusal(carer.reference, leave_reason, "leave"))
            continue
        if _overlaps(diaries.get(carer.id, []), window, visit.id):
            refused.append(
                Refusal(carer.reference, "already booked in an overlapping visit", "busy")
            )
            continue
        minutes_after = committed.get(carer.id, 0) + visit.duration_minutes
        if minutes_after > carer.contracted_minutes_per_week:
            refused.append(
                Refusal(
                    carer.reference,
                    f"would reach {minutes_after} minutes against a contract of "
                    f"{carer.contracted_minutes_per_week}",
                    "hours",
                )
            )
            continue
        available.append(Candidate(carer=carer, minutes_after=minutes_after))
    # Continuity first: when the client's usual carer can take it, they lead.
    # Headroom breaks the remaining ties, so the carer with the most slack
    # absorbs the visit and the tight ones keep their capacity for later.
    usual = usual_carer(database, client_id=visit.client_id, before=visit.visit_date)
    available.sort(
        key=lambda candidate: (
            candidate.carer.id != usual,
            candidate.headroom,
            candidate.carer.reference,
        )
    )
    return available, refused


def shortfalls(database: Database, *, start: date, end: date) -> list[Shortfall]:
    """Every visit in a period nobody is on, with one reason rather than a list.

    A manager reading a rota does not need four reasons for one uncovered visit;
    they need the reason that, if it went away, would cover it. So the refusals
    are tallied by cause and the most common one speaks for the visit, with the
    number of carers behind it.
    """
    rows: list[Shortfall] = []
    for visit in visit_store.unassigned_between(database, start=start, end=end):
        available, refused = candidates(database, visit)
        if available:
            continue
        client = party_store.get_client(database, visit.client_id)
        cause, reason = _dominant(refused)
        rows.append(
            Shortfall(
                visit_id=visit.id,
                client_reference=client.reference,
                visit_date=visit.visit_date,
                window=f"{WEEKDAY_NAMES[visit.visit_date.weekday()]} "
                f"{visit.window_start_minute // 60:02d}:{visit.window_start_minute % 60:02d}",
                cause=cause,
                reason=reason,
                refused_carers=len(refused),
            )
        )
    return rows


def _dominant(refused: list[Refusal]) -> tuple[str, str]:
    """The cause that accounts for the most refusals, and one sentence for it."""
    if not refused:
        return "nobody", "no active carer is on the books"
    tally: dict[str, int] = {}
    first: dict[str, str] = {}
    for refusal in refused:
        tally[refusal.cause] = tally.get(refusal.cause, 0) + 1
        first.setdefault(refusal.cause, refusal.reason)
    cause = sorted(tally.items(), key=lambda item: (-item[1], item[0]))[0][0]
    count = tally[cause]
    if cause == "nobody":
        return cause, first[cause]
    return cause, f"{count} of {len(refused)} carers: {first[cause]}"


def assign(
    database: Database, clock: Clock, *, visit_id: str, carer_reference: str, actor: str
) -> Visit:
    """Put one named carer on one visit, after every constraint has passed."""
    visit = visit_store.get(database, visit_id)
    if visit.state not in (VisitState.PLANNED, VisitState.ASSIGNED):
        raise RuleError(
            "only a visit that has not started can be assigned",
            context={"visit_id": visit.id, "state": str(visit.state)},
        )
    refuse_unassignable_client(database, visit)
    carer = require_carer(database, carer_reference)
    if carer.status is not CarerStatus.ACTIVE:
        raise RuleError(
            "that carer is inactive",
            context={"carer": carer.reference},
        )
    needed = visit.required_skill or risk_skill(database, visit.client_id)
    if needed is not None and needed not in carer_store.skills_for(database, carer.id):
        raise RuleError(
            "that carer does not hold the skill the visit requires",
            context={"carer": carer.reference, "skill": needed},
        )
    unproven = training_requirement(database, carer, needed, on=visit.visit_date)
    if unproven is not None:
        raise RuleError(
            f"that carer cannot be sent to a client: {unproven}",
            hint="record the course with: rotessa training add",
            context={"carer": carer.reference, "skill": str(needed)},
        )
    lapse = blocking_issue(database, carer, visit.visit_date)
    if lapse is not None:
        raise RuleError(
            f"that carer cannot be sent to a client: {lapse}",
            hint="record the renewed clearance before assigning the visit",
            context={"carer": carer.reference, "date": visit.visit_date.isoformat()},
        )
    refuse_unavailable_carer(database, carer, day_on=visit.visit_date)
    if _carer_busy(
        database,
        carer_id=carer.id,
        day_on=visit.visit_date,
        window=_window(visit),
        exclude_visit_id=visit.id,
    ):
        raise ConflictError(
            "that carer already has an overlapping visit",
            hint="pick another carer, or move the visit window",
            context={"carer": carer.reference, "date": visit.visit_date.isoformat()},
        )
    gap = travel_gap(database)
    tight = travel_conflict(
        database,
        carer_id=carer.id,
        day_on=visit.visit_date,
        visit=visit,
        gap_minutes=gap,
    )
    if tight is not None:
        raise ConflictError(
            "that carer has no time to travel to this visit",
            hint=(
                f"their {tight.window} visit that day leaves less than {gap} minutes to get there"
            ),
            context={
                "carer": carer.reference,
                "date": visit.visit_date.isoformat(),
                "other_visit": tight.id,
            },
        )
    refuse_contracted_hours(
        database, carer, day_on=visit.visit_date, minutes=visit.duration_minutes
    )
    require_transition(visit.state, VisitState.ASSIGNED, VISIT_MOVES, entity="visit")
    with database.transaction():
        visit_store.update(
            database,
            visit.id,
            expected_updated_at=visit.updated_at,
            changes={
                "carer_id": carer.id,
                "state": str(VisitState.ASSIGNED),
                "updated_at": store_instant(clock.now()),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="visit.assign",
            entity="visit",
            entity_id=visit.id,
            detail={
                "carer": carer.reference,
                "date": visit.visit_date.isoformat(),
                "window": visit.window,
            },
        )
    return visit_store.get(database, visit.id)
