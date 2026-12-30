"""Funded care plans: starting one, adding weekly lines, and closing reviews."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

from rotessa.clock import Clock
from rotessa.domain.journal import journal
from rotessa.domain.tasks import normalise_task
from rotessa.domain.timeframe import Window
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.ids import new_id
from rotessa.specs.enums import ClientStatus, PlanState
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit


def create_plan(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    starts_on: date,
    actor: str,
    ends_on: date | None = None,
    review_due_on: date | None = None,
) -> CarePlan:
    """Start a care plan, superseding the client's current one."""
    client = party_store.get_client(database, client_id)
    if client.status is ClientStatus.CLOSED:
        raise RuleError(
            "that client's care is closed",
            hint="reopen the client before writing a plan",
            context={"client": client.reference},
        )
    if ends_on is not None and ends_on < starts_on:
        raise InputError(
            "the plan ends before it starts",
            context={"starts_on": starts_on.isoformat(), "ends_on": ends_on.isoformat()},
        )
    existing = plan_store.active_plan_for(database, client.id)
    version = 1 if existing is None else existing.version + 1
    with database.transaction():
        if existing is not None:
            plan_store.set_plan_state(database, existing.id, PlanState.SUPERSEDED)
        plan = CarePlan(
            id=new_id("pln", instant=clock.now()),
            client_id=client.id,
            version=version,
            state=PlanState.ACTIVE,
            starts_on=starts_on,
            ends_on=ends_on,
            review_due_on=review_due_on,
            created_at=clock.now(),
            created_by=actor,
        )
        plan_store.insert_plan(database, plan)
        journal(
            database,
            clock,
            actor,
            action="plan.create",
            entity="plan",
            entity_id=plan.id,
            detail={
                "client": client.reference,
                "version": version,
                "superseded": None if existing is None else existing.version,
            },
        )
        return plan


def add_plan_line(
    database: Database,
    clock: Clock,
    *,
    plan_id: str,
    weekday_value: int,
    window_start: int,
    window_end: int,
    duration_minutes: int,
    task: str,
    actor: str,
    required_skill: str | None = None,
) -> PlanVisit:
    """Add one weekly visit line to a plan."""
    plan = plan_store.get_plan(database, plan_id)
    if plan.state is not PlanState.ACTIVE:
        raise RuleError(
            "that plan is not active",
            hint="add lines to the client's current plan instead",
            context={"plan": plan.id, "state": str(plan.state)},
        )
    window = Window(window_start, window_end)
    if not 1 <= duration_minutes <= window.length:
        raise InputError(
            "the visit duration must fit inside its window",
            context={
                "duration": str(duration_minutes),
                "window_minutes": str(window.length),
            },
        )
    if not task.strip():
        raise InputError("a plan line needs a task", context={"field": "task"})
    skill = None if required_skill is None else required_skill.strip().lower() or None
    with database.transaction():
        for existing in plan_store.plan_visits_for(database, plan.id):
            if existing.weekday != weekday_value:
                continue
            if Window(existing.window_start_minute, existing.window_end_minute).overlaps(window):
                raise DuplicateError(
                    "the plan already has a visit in that window on that day",
                    context={"weekday": str(weekday_value), "window": window.describe()},
                )
        line = PlanVisit(
            id=new_id("plv", instant=clock.now()),
            care_plan_id=plan.id,
            weekday=weekday_value,
            window_start_minute=window.start,
            window_end_minute=window.end,
            duration_minutes=duration_minutes,
            required_skill=skill,
            task=normalise_task(task),
        )
        plan_store.insert_plan_visit(database, line)
        journal(
            database,
            clock,
            actor,
            action="plan.add_line",
            entity="plan",
            entity_id=plan.id,
            detail={
                "weekday": weekday_value,
                "window": window.describe(),
                "minutes": duration_minutes,
                "task": line.task,
            },
        )
        return line


DEFAULT_REVIEW_INTERVAL_DAYS = 90


def review_plan(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    reviewed_on: date,
    actor: str,
    next_due_on: date | None = None,
    note: str = "",
) -> CarePlan:
    """Close a review by rolling the plan into its next version.

    The reviewed plan is superseded and a successor starts on the review day
    with the same lines carried over, so the rota keeps generating visits
    without a gap while the coordinator edits the new version. A review that
    happens before it was due is allowed and recorded as early: care needs
    change when they change, not when the diary says so.
    """
    client = party_store.get_client(database, client_id)
    current = plan_store.active_plan_for(database, client.id)
    if current is None:
        raise RuleError(
            "that client has no active care plan",
            hint="create a plan before reviewing it",
            context={"client": client.reference},
        )
    if not plan_store.plan_visits_for(database, current.id):
        # Reviewing a plan with nothing in it rolls an empty version forward, and every visit
        # the client's care depends on then belongs to a version that starts later. The rota
        # generates nothing and says the dates are outside the plan, which reads as a rota bug.
        raise RuleError(
            "that care plan has no visits to review",
            hint="add the plan's lines first: rotessa plan line",
            context={"client": client.reference, "plan": current.version},
        )
    if reviewed_on < current.starts_on:
        raise InputError(
            "a plan cannot be reviewed before it starts",
            context={
                "starts_on": current.starts_on.isoformat(),
                "reviewed_on": reviewed_on.isoformat(),
            },
        )
    due = next_due_on or reviewed_on + timedelta(days=DEFAULT_REVIEW_INTERVAL_DAYS)
    if due <= reviewed_on:
        raise InputError(
            "the next review must fall after this one",
            context={"next_due_on": due.isoformat(), "reviewed_on": reviewed_on.isoformat()},
        )
    early = current.review_due_on is not None and reviewed_on < current.review_due_on
    successor = create_plan(
        database,
        clock,
        client_id=client.id,
        starts_on=reviewed_on,
        actor=actor,
        review_due_on=due,
    )
    carried = plan_store.plan_visits_for(database, current.id)
    with database.transaction():
        for line in carried:
            plan_store.insert_plan_visit(
                database,
                replace(line, id=new_id("plv", instant=clock.now()), care_plan_id=successor.id),
            )
        journal(
            database,
            clock,
            actor,
            action="plan.review",
            entity="plan",
            entity_id=successor.id,
            detail={
                "client": client.reference,
                "from_version": current.version,
                "to_version": successor.version,
                "lines": len(carried),
                "next_due_on": due.isoformat(),
                "early": early,
                "note": note.strip(),
            },
        )
    return plan_store.get_plan(database, successor.id)
