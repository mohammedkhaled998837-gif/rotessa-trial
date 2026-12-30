"""Recording what went wrong, and counting it.

An incident is a fact with a day, a category and a severity, not a note on a
visit. It can point at the visit it happened on, but it does not need one: a
safeguarding concern raised by a neighbour has no visit behind it, and refusing
to record it would be the worst possible design.

The one rule that matters here is that an incident must say what happened. A
row with a category and no sentence is a tick box, and a tick box cannot be
investigated.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id, require_text
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction

MAX_SUMMARY_CHARS = 2_000


@dataclass(frozen=True, slots=True)
class OpenIncident:
    """An incident still open, with how long it has been open and what is late."""

    incident_id: str
    client_reference: str
    category: IncidentCategory
    severity: IncidentSeverity
    occurred_on: date
    days_open: int
    actions_open: int
    actions_overdue: int


#: Days an incident may stay open before it is reported as overdue.
OPEN_INCIDENT_DAYS = 28


@dataclass(frozen=True, slots=True)
class SeverityTally:
    """How many incidents of one severity a period held."""

    severity: IncidentSeverity
    count: int


def report(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    category: IncidentCategory,
    severity: IncidentSeverity,
    summary: str,
    occurred_on: date,
    actor: str,
    visit_id: str | None = None,
    action_taken: str = "",
) -> Incident:
    """Write an incident into the record."""
    client = party_store.get_client(database, client_id)
    cleaned = require_text(
        summary,
        subject="description",
        maximum=MAX_SUMMARY_CHARS,
        empty_message="an incident needs a description of what happened",
        empty_hint="one or two sentences is enough; a category alone is not a record",
    )
    refuse_future(
        occurred_on,
        today=clock.today(),
        field="occurred_on",
        message="an incident cannot be dated in the future",
    )
    if visit_id is not None:
        visit = visit_store.get(database, visit_id)
        if visit.client_id != client.id:
            raise RuleError(
                "that visit is for a different client",
                hint="link the incident to a visit for the same client",
                context={"visit_id": visit.id},
            )
        if visit.visit_date != occurred_on:
            raise InputError(
                "the incident day does not match the visit",
                hint="an incident on a visit happens on the day of that visit",
                context={
                    "visit_date": visit.visit_date.isoformat(),
                    "occurred_on": occurred_on.isoformat(),
                },
            )
    incident = Incident(
        id=new_id("inc", instant=clock.now()),
        client_id=client.id,
        visit_id=visit_id,
        occurred_on=occurred_on,
        category=category,
        severity=severity,
        summary=cleaned,
        action_taken=action_taken.strip(),
        reported_by=actor,
        created_at=clock.now(),
    )
    with database.transaction():
        incident_store.insert(database, incident)
        journal(
            database,
            clock,
            actor,
            action="incident.report",
            entity="incident",
            entity_id=incident.id,
            detail={
                "client": client.reference,
                "category": str(category),
                "severity": str(severity),
                "occurred_on": occurred_on.isoformat(),
            },
        )
    return incident


def for_period(database: Database, *, start: date, end: date) -> list[Incident]:
    """Every incident in a period, oldest first."""
    if end < start:
        raise InputError(
            "the incident period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    return incident_store.between(database, start=start, end=end)


def by_severity(incidents: list[Incident]) -> list[SeverityTally]:
    """Count a set of incidents by severity, worst first."""
    tally: dict[IncidentSeverity, int] = {}
    for incident in incidents:
        tally[incident.severity] = tally.get(incident.severity, 0) + 1
    order = {IncidentSeverity.HIGH: 0, IncidentSeverity.MEDIUM: 1, IncidentSeverity.LOW: 2}
    return [
        SeverityTally(severity=severity, count=count)
        for severity, count in sorted(tally.items(), key=lambda item: order[item[0]])
    ]


def add_action(
    database: Database,
    clock: Clock,
    *,
    incident_id: str,
    description: str,
    owner: str,
    due_on: date,
    actor: str,
) -> IncidentAction:
    """Record what the agency will do about an incident, and who owns it."""
    incident = incident_store.get(database, incident_id)
    cleaned = require_text(
        description,
        subject="description",
        maximum=MAX_SUMMARY_CHARS,
        empty_message="an action needs a description of what will be done",
    )
    cleaned_owner = require_text(
        owner,
        subject="owner",
        maximum=200,
        empty_message="an action needs an owner",
        empty_hint="a name is enough: somebody has to be answerable for it",
    )
    if incident.state is IncidentState.CLOSED:
        raise RuleError(
            "that incident is closed",
            hint="reopen it before adding another action",
            context={"incident": incident.id},
        )
    if due_on < incident.occurred_on:
        raise InputError(
            "an action cannot be due before the incident happened",
            context={
                "occurred_on": incident.occurred_on.isoformat(),
                "due_on": due_on.isoformat(),
            },
        )
    action = IncidentAction(
        id=new_id("ina", instant=clock.now()),
        incident_id=incident.id,
        description=cleaned,
        owner=cleaned_owner,
        due_on=due_on,
        done_on=None,
        done_by=None,
        created_at=clock.now(),
        created_by=actor,
    )
    with database.transaction():
        incident_store.insert_action(database, action)
        journal(
            database,
            clock,
            actor,
            action="incident.action",
            entity="incident",
            entity_id=incident.id,
            detail={"owner": cleaned_owner, "due_on": due_on.isoformat()},
        )
    return action


def complete_action(
    database: Database,
    clock: Clock,
    *,
    incident_id: str,
    action_id: str,
    actor: str,
    done_on: date | None = None,
) -> IncidentAction:
    """Mark one action done, and keep who did it and when."""
    incident_store.get(database, incident_id)
    action = next(
        (row for row in incident_store.actions_for(database, incident_id) if row.id == action_id),
        None,
    )
    if action is None:
        raise InputError(
            "no such action on that incident",
            context={"incident_id": incident_id, "action_id": action_id},
        )
    if action.done_on is not None:
        raise RuleError(
            "that action is already done",
            context={"action_id": action.id, "done_on": action.done_on.isoformat()},
        )
    completed_on = done_on or clock.today()
    with database.transaction():
        incident_store.complete_action(database, action.id, done_on=completed_on, done_by=actor)
        journal(
            database,
            clock,
            actor,
            action="incident.action_done",
            entity="incident",
            entity_id=incident_id,
            detail={"action": action.id, "done_on": completed_on.isoformat()},
        )
    refreshed = [
        row for row in incident_store.actions_for(database, incident_id) if row.id == action.id
    ]
    return refreshed[0]


def close(
    database: Database, clock: Clock, *, incident_id: str, actor: str, note: str = ""
) -> Incident:
    """Close an incident, which needs its actions finished first.

    An incident with no actions is an incident nobody learned from, and one with
    actions still open is an answer half given. Both are refused, because a
    closed incident is the claim that the agency dealt with it.
    """
    incident = incident_store.get(database, incident_id)
    if incident.state is IncidentState.CLOSED:
        raise RuleError(
            "that incident is already closed",
            context={"incident": incident.id, "closed_on": str(incident.closed_on)},
        )
    actions = incident_store.actions_for(database, incident.id)
    if not actions:
        raise RuleError(
            "that incident has no actions recorded",
            hint="record what will be done about it before closing it",
            context={"incident": incident.id},
        )
    outstanding = [action for action in actions if action.done_on is None]
    if outstanding:
        raise RuleError(
            f"{len(outstanding)} of {len(actions)} actions are still open",
            hint=f"the first one is due {outstanding[0].due_on.isoformat()}",
            context={"incident": incident.id},
        )
    today = clock.today()
    with database.transaction():
        incident_store.set_state(
            database, incident.id, state=IncidentState.CLOSED, on=today, by=actor
        )
        journal(
            database,
            clock,
            actor,
            action="incident.close",
            entity="incident",
            entity_id=incident.id,
            detail={"actions": str(len(actions)), "note": note.strip()},
        )
    return incident_store.get(database, incident.id)


def reopen(database: Database, clock: Clock, *, incident_id: str, actor: str) -> Incident:
    """Reopen a closed incident, because new information arrives."""
    incident = incident_store.get(database, incident_id)
    if incident.state is IncidentState.OPEN:
        raise RuleError("that incident is already open", context={"incident": incident.id})
    today = clock.today()
    with database.transaction():
        incident_store.set_state(
            database, incident.id, state=IncidentState.OPEN, on=today, by=actor
        )
        journal(
            database,
            clock,
            actor,
            action="incident.reopen",
            entity="incident",
            entity_id=incident.id,
            detail={"closed_on": str(incident.closed_on)},
        )
    return incident_store.get(database, incident.id)


def get(database: Database, incident_id: str) -> Incident:
    """One incident by id, or a refusal naming what was asked for."""
    return incident_store.get(database, incident_id)


def actions(database: Database, incident_id: str) -> list[IncidentAction]:
    """Every action on one incident, soonest due first."""
    incident_store.get(database, incident_id)
    return incident_store.actions_for(database, incident_id)


def open_incidents(database: Database, *, as_of: date) -> list[OpenIncident]:
    """Every incident still open, oldest first, with its late actions counted.

    An incident that stays open is a question nobody answered, and an action
    past its due date is the same question with a name against it. Both are on
    one page because a manager chasing one is chasing the other.
    """
    rows: list[OpenIncident] = []
    for incident in incident_store.between(database, start=date(1970, 1, 1), end=as_of):
        if incident.state is not IncidentState.OPEN:
            continue
        actions = incident_store.actions_for(database, incident.id)
        outstanding = [action for action in actions if action.done_on is None]
        client = party_store.get_client(database, incident.client_id)
        rows.append(
            OpenIncident(
                incident_id=incident.id,
                client_reference=client.reference,
                category=incident.category,
                severity=incident.severity,
                occurred_on=incident.occurred_on,
                days_open=(as_of - incident.occurred_on).days,
                actions_open=len(outstanding),
                actions_overdue=len([a for a in outstanding if a.due_on < as_of]),
            )
        )
    rows.sort(key=lambda row: (-row.days_open, row.client_reference))
    return rows
