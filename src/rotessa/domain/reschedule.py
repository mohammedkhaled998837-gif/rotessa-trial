"""Moving a visit to a different time, without breaking the rota.

A reschedule is not an edit of two numbers: the new window has to be checked
against the carer's other visits, the travel gap, the client's plan and the
carer's weekly hours. This module does that check in one place so a moved visit
cannot slip past the rules that a new visit has to satisfy.

Only a visit that has not started may move. Once a carer is at the door, the
honest record is what happened, not where it was meant to happen.
"""

from __future__ import annotations

from datetime import date

from rotessa.domain.base import Clock, InputError, RuleError, journal
from rotessa.domain.continuity import travel_conflict, travel_gap
from rotessa.domain.coverage_guards import (
    refuse_contracted_hours,
    refuse_unavailable_carer,
)
from rotessa.domain.publication import require_republish
from rotessa.domain.timeframe import Window
from rotessa.errors import ConflictError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Visit


def move(
    database: Database,
    clock: Clock,
    *,
    visit_id: str,
    window_start: int,
    window_end: int,
    actor: str,
    duration_minutes: int | None = None,
    after_publish: bool = False,
) -> Visit:
    """Move a visit to a new window, re-checking every constraint that applies."""
    visit = visit_store.get(database, visit_id)
    require_republish(database, visit.visit_date, told_carers=after_publish)
    if visit.state not in (VisitState.PLANNED, VisitState.ASSIGNED):
        raise RuleError(
            "only a visit that has not started can be moved",
            context={"visit_id": visit.id, "state": str(visit.state)},
        )
    window = Window(window_start, window_end)
    duration = visit.duration_minutes if duration_minutes is None else duration_minutes
    if not 1 <= duration <= window.length:
        raise InputError(
            "the duration must fit inside the new window",
            context={"duration": str(duration), "window_minutes": str(window.length)},
        )
    if visit.carer_id is not None:
        carer = carer_store.get(database, visit.carer_id)
        refuse_unavailable_carer(database, carer, day_on=visit.visit_date)
        refuse_contracted_hours(
            database,
            carer,
            day_on=visit.visit_date,
            minutes=duration,
            replacing_minutes=visit.duration_minutes,
        )
        gap = travel_gap(database)
        moved = Visit(
            id=visit.id,
            client_id=visit.client_id,
            plan_visit_id=visit.plan_visit_id,
            carer_id=visit.carer_id,
            visit_date=visit.visit_date,
            window_start_minute=window.start,
            window_end_minute=window.end,
            duration_minutes=duration,
            task=visit.task,
            required_skill=visit.required_skill,
            state=visit.state,
            started_at=visit.started_at,
            completed_at=visit.completed_at,
            minutes_delivered=visit.minutes_delivered,
            outcome_note=visit.outcome_note,
            created_at=visit.created_at,
            updated_at=visit.updated_at,
        )
        tight = travel_conflict(
            database,
            carer_id=visit.carer_id,
            day_on=visit.visit_date,
            visit=moved,
            gap_minutes=gap,
        )
        if tight is not None:
            raise ConflictError(
                "the new time clashes with another visit for that carer",
                hint=(
                    f"{carer.reference} is at {tight.window} that day and needs "
                    f"{gap} minutes to travel"
                ),
                context={"visit_id": visit.id, "other_visit": tight.id},
            )
    with database.transaction():
        visit_store.update(
            database,
            visit.id,
            expected_updated_at=visit.updated_at,
            changes={
                "window_start_minute": window.start,
                "window_end_minute": window.end,
                "duration_minutes": duration,
                "updated_at": store_instant(clock.now()),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="visit.move",
            entity="visit",
            entity_id=visit.id,
            detail={
                "from": visit.window,
                "to": window.describe(),
                "date": visit.visit_date.isoformat(),
            },
        )
    return visit_store.get(database, visit.id)


def visits_on(database: Database, day_on: date) -> int:
    """How many visits a day carries, for a workload check before a move."""
    return len(visit_store.between(database, start=day_on, end=day_on))
