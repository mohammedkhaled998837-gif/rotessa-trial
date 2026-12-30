"""The carer's own record: registering them, their skills, their week and their leave.

A carer who never works Tuesdays is a pattern, not leave: it repeats, and the
rota respects it. Leave is a stretch of days, and it is what makes an uncovered
visit able to say whether the carer was away or simply never works that day.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.clock import format_instant
from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, CarerPattern
from rotessa.store.settings import SEQUENCE_CARER, format_carer_reference, take_number

WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

#: How far ahead a weekly pattern is checked against the diary.
#:
#: A pattern is not a booking: it is a rule that repeats until it is removed. The
#: rota is written a quarter ahead, so a pattern that clashes with visits inside
#: that horizon is a rota that already has nobody turning up.
PATTERN_HORIZON_WEEKS = 12


def register_carer(
    database: Database,
    clock: Clock,
    *,
    name: str,
    contracted_minutes_per_week: int,
    pay_rate_cents: int,
    actor: str,
    employment_type: EmploymentType = EmploymentType.EMPLOYED,
    skills: Sequence[str] = (),
) -> Carer:
    """Add a carer with their contract, rate and skills."""
    cleaned = name.strip()
    if not cleaned:
        raise InputError("a carer needs a name", context={"field": "name"})
    if contracted_minutes_per_week < 0:
        raise InputError(
            "contracted minutes cannot be negative",
            context={"field": "contract"},
        )
    if pay_rate_cents <= 0:
        raise InputError("the pay rate must be positive", context={"field": "pay"})
    with database.transaction():
        now = clock.now()
        number = take_number(database, SEQUENCE_CARER)
        carer = Carer(
            id=new_id("car", instant=now),
            reference=format_carer_reference(number),
            name=cleaned,
            employment_type=employment_type,
            contracted_minutes_per_week=contracted_minutes_per_week,
            pay_rate_cents=pay_rate_cents,
            status=CarerStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        )
        carer_store.insert(database, carer)
        for skill in skills:
            carer_store.add_skill(database, carer.id, skill)
        journal(
            database,
            clock,
            actor,
            action="carer.create",
            entity="carer",
            entity_id=carer.id,
            detail={
                "reference": carer.reference,
                "contract_minutes": contracted_minutes_per_week,
                "skills": sorted(skill.strip().lower() for skill in skills),
            },
        )
        return carer


def add_carer_skill(
    database: Database, clock: Clock, *, carer_id: str, skill: str, actor: str
) -> None:
    """Give a carer a skill, which is what lets them take matching visits."""
    carer = carer_store.get(database, carer_id)
    with database.transaction():
        carer_store.add_skill(database, carer.id, skill)
        journal(
            database,
            clock,
            actor,
            action="carer.add_skill",
            entity="carer",
            entity_id=carer.id,
            detail={"skill": skill.strip().lower()},
        )


WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True, slots=True)
class PatternResult:
    """What recording a weekly pattern did to the rota."""

    pattern: CarerPattern
    released_visit_ids: tuple[str, ...]

    @property
    def affected(self) -> int:
        """How many visits went back to the unassigned pool."""
        return len(self.released_visit_ids)


def add_pattern(
    database: Database,
    clock: Clock,
    *,
    carer_id: str,
    weekday: int,
    actor: str,
    note: str = "",
    release_visits: bool = False,
) -> PatternResult:
    """Record a weekday this carer never works.

    A pattern is not leave: leave is a period and it is booked, while a pattern
    repeats every week. The rota reads both, and the refusal says which one it
    hit, because "unavailable" without a reason sends a coordinator hunting.

    Leave refuses to be recorded while the carer still has visits inside it,
    because leave that leaves visits assigned to an absent carer looks covered
    and is not. A pattern that repeats every week has the same problem, so it is
    checked against the diary the same way, over the horizon the rota is written.
    """
    carer = carer_store.get(database, carer_id)
    if not 0 <= weekday <= 6:
        raise InputError(
            "a weekday is a number from 0 (Monday) to 6 (Sunday)",
            context={"field": "weekday", "value": str(weekday)},
        )
    for held, _ in carer_store.patterns_for(database, carer.id):
        if held == weekday:
            raise RuleError(
                f"{carer.reference} already never works {WEEKDAY_NAMES[weekday]}s",
                hint="the pattern is already on the record",
                context={"carer": carer.reference, "weekday": str(weekday)},
            )
    today = clock.today()
    pattern = CarerPattern(
        id=new_id("cpt", instant=clock.now()),
        carer_id=carer.id,
        weekday=weekday,
        note=note.strip(),
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        released = carer_store.add_pattern(
            database,
            pattern,
            from_day=today,
            horizon_days=PATTERN_HORIZON_WEEKS * 7,
            release=release_visits,
            updated_at=format_instant(clock.now()),
            message=(
                f"{carer.reference} already has {{count}} visit(s) on "
                f"{WEEKDAY_NAMES[weekday]}s inside the rota horizon"
            ),
            hint="pass --release to return them to the unassigned pool",
        )
        journal(
            database,
            clock,
            actor,
            action="carer.pattern",
            entity="carer",
            entity_id=carer.id,
            detail={
                "weekday": WEEKDAY_NAMES[weekday],
                "note": pattern.note,
                "released": len(released),
            },
        )
    return PatternResult(pattern=pattern, released_visit_ids=released)


def patterns(database: Database, carer_id: str) -> list[tuple[int, str]]:
    """The weekdays a carer never works, with the note beside each one."""
    carer_store.get(database, carer_id)
    return carer_store.patterns_for(database, carer_id)


def add_leave(
    database: Database,
    clock: Clock,
    *,
    carer_id: str,
    starts_on: date,
    ends_on: date,
    reason: str,
    actor: str,
    release_visits: bool = False,
) -> LeaveResult:
    """Record a period a carer cannot work.

    Leave that leaves visits assigned to an absent carer is worse than no leave
    record at all: the rota looks covered and nobody turns up. So recording
    leave refuses when the carer already has visits in the period, unless the
    caller asks for them to be released back to the unassigned pool, which is
    what an agency does next anyway.
    """
    carer = carer_store.get(database, carer_id)
    if ends_on < starts_on:
        raise InputError(
            "leave ends before it starts",
            context={"starts_on": starts_on.isoformat(), "ends_on": ends_on.isoformat()},
        )
    if not reason.strip():
        raise InputError("leave needs a reason", context={"field": "reason"})
    with database.transaction():
        released = carer_store.add_unavailability(
            database,
            entry_id=new_id("una", instant=clock.now()),
            carer_id=carer.id,
            starts_on=starts_on,
            ends_on=ends_on,
            reason=reason,
            release=release_visits,
            updated_at=format_instant(clock.now()),
            message=(f"{carer.reference} already has {{count}} visit(s) in the period"),
            hint=("pass --release to return them to the unassigned pool, or pick other days"),
        )
        journal(
            database,
            clock,
            actor,
            action="carer.leave",
            entity="carer",
            entity_id=carer.id,
            detail={
                "from": starts_on.isoformat(),
                "to": ends_on.isoformat(),
                "reason": reason.strip(),
                "released": len(released),
            },
        )
    return LeaveResult(released_visit_ids=released, affected=len(released))


@dataclass(frozen=True, slots=True)
class LeaveResult:
    """What recording a period of leave did to the rota."""

    released_visit_ids: tuple[str, ...]
    affected: int
