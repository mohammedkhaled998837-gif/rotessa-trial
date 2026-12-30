"""Turning a care plan into dated visits.

A plan says "Tuesdays and Fridays, 09:00-11:00, personal care". Generating a
rota period turns that into four dated visits with a window and a duration,
and nothing else: assignment is a separate act, so a visit exists whether or
not anyone has taken it yet. That separation is what makes an uncovered visit
visible instead of invisible.

Generation is idempotent. Running it twice over the same period adds nothing,
because a plan line that already has a visit on a date is skipped. Running it
over a period that overlaps a plan's end date stops at the end date.

A contract that has been served notice stops the rota on the day it ends. Care booked past that
day is care the funder is no longer paying for, so the generator counts those days as
``after_contract`` and writes nothing, the same way it treats a pause.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import SystemClock
from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id
from rotessa.domain.pauses import covering as pause_covering
from rotessa.domain.tasks import normalise_task
from rotessa.domain.timeframe import dates_between
from rotessa.specs.enums import ClientStatus, PlanState, VisitState
from rotessa.store import notices as notice_store
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import pricing
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class GenerationResult:
    """What one generation run created, and what it deliberately skipped."""

    created: tuple[Visit, ...]
    already_present: int
    outside_plan: int
    paused: int = 0
    after_contract: int = 0

    @property
    def created_count(self) -> int:
        return len(self.created)


def generate(
    database: Database,
    clock: Clock,
    *,
    client_reference: str,
    start: date,
    end: date,
    actor: str,
) -> GenerationResult:
    """Create the visits a client's active plan calls for in a window."""
    if end < start:
        raise InputError(
            "the rota period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    client = party_store.find_client(database, client_reference)
    if client is None:
        raise InputError(
            "no client with that reference",
            hint="run: rotessa client list",
            context={"reference": client_reference},
        )
    if client.status is not ClientStatus.ACTIVE:
        raise RuleError(
            "that client's care is not active",
            context={"client": client.reference, "status": str(client.status)},
        )
    plan = plan_store.plan_in_force(database, client.id, on=start)
    if plan is None:
        raise RuleError(
            "that client has no active care plan",
            hint="create one with: rotessa plan create",
            context={"client": client.reference},
        )
    if plan.state is PlanState.ENDED:
        raise RuleError(
            "that care plan has ended",
            context={"plan": plan.id, "state": str(plan.state)},
        )
    contract_end = notice_store.ends_by_funder(database).get(client.funder_id)
    created: list[Visit] = []
    already = 0
    outside = 0
    paused = 0
    after_contract = 0
    with database.transaction():
        for plan_visit in plan_store.plan_visits_for(database, plan.id):
            existing = visit_store.existing_plan_dates(
                database, plan_visit_id=plan_visit.id, start=start, end=end
            )
            for day_on in dates_between(start, end):
                if day_on.weekday() != plan_visit.weekday:
                    continue
                if day_on < plan.starts_on or (plan.ends_on is not None and day_on > plan.ends_on):
                    outside += 1
                    continue
                if day_on in existing:
                    already += 1
                    continue
                if contract_end is not None and day_on > contract_end:
                    after_contract += 1
                    continue
                if pause_covering(database, client_id=client.id, day_on=day_on) is not None:
                    paused += 1
                    continue
                created.append(
                    _create_visit(
                        database,
                        clock,
                        plan_visit_id=plan_visit.id,
                        client_id=client.id,
                        day_on=day_on,
                        window_start=plan_visit.window_start_minute,
                        window_end=plan_visit.window_end_minute,
                        duration=plan_visit.duration_minutes,
                        task=plan_visit.task,
                        skill=plan_visit.required_skill,
                    )
                )
        if created:
            journal(
                database,
                clock,
                actor,
                action="roster.generate",
                entity="client",
                entity_id=client.id,
                detail={
                    "client": client.reference,
                    "plan": plan.version,
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "created": len(created),
                },
            )
    return GenerationResult(
        created=tuple(created),
        already_present=already,
        outside_plan=outside,
        paused=paused,
        after_contract=after_contract,
    )


def _create_visit(
    database: Database,
    clock: Clock,
    *,
    plan_visit_id: str,
    client_id: str,
    day_on: date,
    window_start: int,
    window_end: int,
    duration: int,
    task: str,
    skill: str | None,
) -> Visit:
    now = clock.now()
    visit = Visit(
        id=new_id("vis", instant=now),
        client_id=client_id,
        plan_visit_id=plan_visit_id,
        carer_id=None,
        visit_date=day_on,
        window_start_minute=window_start,
        window_end_minute=window_end,
        duration_minutes=duration,
        task=normalise_task(task),
        required_skill=skill,
        state=VisitState.PLANNED,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=None,
        created_at=now,
        updated_at=now,
    )
    with database.transaction():
        visit_store.insert(database, visit)
    return visit


def planned_minutes(database: Database, *, client_reference: str) -> int:
    """Minutes per week the client's active plan asks for."""
    client = party_store.find_client(database, client_reference)
    if client is None:
        raise InputError("no client with that reference", context={"reference": client_reference})
    plan = plan_store.active_plan_for(database, client.id)
    if plan is None:
        return 0
    return plan_store.planned_minutes_per_week(database, plan.id)


def unfunded_minutes(
    database: Database, *, client_reference: str, as_of: date | None = None
) -> int:
    """Planned minutes the funder has not agreed to pay for.

    A funder contract caps funded minutes per week. Anything the plan asks for
    beyond that cap is real care the agency delivers and cannot bill, so it is
    reported rather than trimmed: the plan is what the client needs.
    """
    client = party_store.find_client(database, client_reference)
    if client is None:
        raise InputError("no client with that reference", context={"reference": client_reference})
    funder = party_store.get_funder(database, client.funder_id)
    funder = pricing.funder_on(database, funder, as_of or SystemClock().today())
    planned = planned_minutes(database, client_reference=client_reference)
    if funder.funded_minutes_per_week is None:
        return 0
    return max(0, planned - funder.funded_minutes_per_week)
