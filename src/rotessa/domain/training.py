"""The training matrix: which carer holds which course, and for how long.

A rota line asks for a skill. A skill is only worth asking for if somebody can
show the course behind it, so the matrix answers three questions per carer and
mandatory course: is it current, does it lapse soon, and has it lapsed or never
happened at all.

The matrix is a matrix rather than a list because that is how an inspection
reads it: a row per carer, a column per course, and the gaps are what the eye
finds. A lapse is reported, and it takes the carer out of cover for the visits
that need that course, because a certificate is not a formality.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, DuplicateError, InputError, journal, new_id
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import CarerStatus, TrainingCourse
from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Training

#: Courses every active carer is expected to hold, and how often they renew.
MANDATORY_COURSES: tuple[TrainingCourse, ...] = (
    TrainingCourse.SAFEGUARDING,
    TrainingCourse.MOVING_AND_HANDLING,
    TrainingCourse.MEDICATION,
    TrainingCourse.FIRST_AID,
)

#: The course that evidences a skill a visit can ask for. A skill nobody can
#: evidence is a word on a rota line, so the two are tied together here rather
#: than in the command that assigns a visit.
SKILL_COURSES: dict[str, TrainingCourse] = {
    "moving": TrainingCourse.MOVING_AND_HANDLING,
    "moving_and_handling": TrainingCourse.MOVING_AND_HANDLING,
    "medication": TrainingCourse.MEDICATION,
    "first_aid": TrainingCourse.FIRST_AID,
    "safeguarding": TrainingCourse.SAFEGUARDING,
}

#: How long before a lapse the matrix starts calling it expiring.
EXPIRING_WITHIN_DAYS = 30

MAX_PROVIDER_CHARS = 200
MAX_REFERENCE_CHARS = 100


@dataclass(frozen=True, slots=True)
class TrainingState:
    """One cell of the matrix: a carer, a course, and where it stands."""

    carer_reference: str
    carer_name: str
    course: TrainingCourse
    completed_on: date | None
    expires_on: date | None
    days_left: int | None
    state: str


def record(
    database: Database,
    clock: Clock,
    *,
    carer_id: str,
    course: TrainingCourse,
    completed_on: date,
    actor: str,
    expires_on: date | None = None,
    provider: str = "",
    reference: str = "",
) -> Training:
    """Put one completed course on a carer's record."""
    carer = carer_store.get(database, carer_id)
    today = clock.today()
    refuse_future(
        completed_on,
        today=today,
        field="completed_on",
        message="a course cannot be completed in the future",
    )
    if expires_on is not None and expires_on <= completed_on:
        raise InputError(
            "the course expires on or before the day it was completed",
            context={
                "completed_on": completed_on.isoformat(),
                "expires_on": expires_on.isoformat(),
            },
        )
    cleaned_provider = provider.strip()
    if len(cleaned_provider) > MAX_PROVIDER_CHARS:
        raise InputError(
            f"the provider is longer than {MAX_PROVIDER_CHARS} characters",
            context={"field": "provider"},
        )
    cleaned_reference = reference.strip()
    if len(cleaned_reference) > MAX_REFERENCE_CHARS:
        raise InputError(
            f"the reference is longer than {MAX_REFERENCE_CHARS} characters",
            context={"field": "reference"},
        )
    for existing in training_store.for_carer(database, carer.id):
        if existing.course is course and existing.completed_on == completed_on:
            raise DuplicateError(
                f"{carer.reference} already has {course} from that day",
                hint="a renewal is a new completion date, not a second row on the same one",
                context={"carer": carer.reference, "course": str(course)},
            )
    training = Training(
        id=new_id("trn", instant=clock.now()),
        carer_id=carer.id,
        course=course,
        completed_on=completed_on,
        expires_on=expires_on,
        provider=cleaned_provider,
        reference=cleaned_reference,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        training_store.insert(database, training)
        journal(
            database,
            clock,
            actor,
            action="training.record",
            entity="carer",
            entity_id=carer.id,
            detail={
                "carer": carer.reference,
                "course": str(course),
                "completed_on": completed_on.isoformat(),
                "expires_on": "" if expires_on is None else expires_on.isoformat(),
            },
        )
    return training


def for_carer(database: Database, carer_id: str) -> list[Training]:
    """Every course on one carer, newest first."""
    carer_store.get(database, carer_id)
    return training_store.for_carer(database, carer_id)


def current(database: Database, carer_id: str, course: TrainingCourse, *, as_of: date) -> bool:
    """Whether the carer holds a course that has not lapsed on the given day."""
    latest = training_store.latest_per_course(database, carer_id).get(course)
    if latest is None:
        return False
    return latest.expires_on is None or latest.expires_on >= as_of


def requirement(database: Database, carer: Carer, skill: str | None, *, on: date) -> str | None:
    """Why the carer's evidence for a skill does not hold on that day, or None.

    The assignment path asks this before a visit is given to anybody: a carer
    who never did the course, or whose certificate lapsed before the visit,
    cannot take it. The reason names the course and the day, because "not
    qualified" is not something a manager can act on.
    """
    course = course_for(skill)
    if course is None:
        return None
    held = training_store.latest_per_course(database, carer.id).get(course)
    return course_issue(course, held, on)


def course_for(skill: str | None) -> TrainingCourse | None:
    return None if skill is None else SKILL_COURSES.get(skill.strip().lower())


def course_issue(course: TrainingCourse, held: Training | None, on: date) -> str | None:
    if held is None:
        return f"the {course} course is not on record"
    if held.expires_on is not None and held.expires_on < on:
        return f"the {course} certificate lapsed on {held.expires_on.isoformat()}"
    return None


def matrix(
    database: Database, *, as_of: date, courses: tuple[TrainingCourse, ...] | None = None
) -> list[TrainingState]:
    """Every active carer against every course, gaps first."""
    wanted = courses or MANDATORY_COURSES
    rows: list[TrainingState] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        latest = training_store.latest_per_course(database, carer.id)
        for course in wanted:
            rows.append(_state(carer, course, latest.get(course), as_of=as_of))
    rows.sort(key=lambda row: (_ORDER[row.state], row.days_left or 0, row.carer_reference))
    return rows


_ORDER = {"missing": 0, "expired": 1, "expiring": 2, "current": 3}


def _state(
    carer: Carer, course: TrainingCourse, held: Training | None, *, as_of: date
) -> TrainingState:
    if held is None:
        return TrainingState(
            carer_reference=carer.reference,
            carer_name=carer.name,
            course=course,
            completed_on=None,
            expires_on=None,
            days_left=None,
            state="missing",
        )
    days_left = held.days_left(as_of=as_of)
    if days_left is not None and days_left < 0:
        state = "expired"
    elif days_left is not None and days_left <= EXPIRING_WITHIN_DAYS:
        state = "expiring"
    else:
        state = "current"
    return TrainingState(
        carer_reference=carer.reference,
        carer_name=carer.name,
        course=course,
        completed_on=held.completed_on,
        expires_on=held.expires_on,
        days_left=days_left,
        state=state,
    )


def gaps(database: Database, *, as_of: date) -> list[TrainingState]:
    """The cells an inspection would mark: never done, or lapsed."""
    return [row for row in matrix(database, as_of=as_of) if row.state in ("missing", "expired")]


def next_renewal(database: Database, carer_id: str, *, as_of: date) -> date | None:
    """The soonest lapse on a carer, which is what a manager diarises."""
    dates = [
        training.expires_on
        for training in training_store.latest_per_course(database, carer_id).values()
        if training.expires_on is not None and training.expires_on >= as_of
    ]
    return min(dates) if dates else None
