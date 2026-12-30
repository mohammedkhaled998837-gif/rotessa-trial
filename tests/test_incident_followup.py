"""What was done about an incident, and whether it is closed.

The rule that matters is the one an inspector tests: an incident is closed only
when the agency has said what it would do and has done it.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incidents as incident_service
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store.database import Database
from tests.factories import seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def reported(desk: Database):
    return incident_service.report(
        desk,
        CLOCK,
        client_id="cli_1",
        category=IncidentCategory.FALL,
        severity=IncidentSeverity.HIGH,
        summary="found beside the bed, no injury",
        occurred_on=MONDAY,
        actor="carer",
    )


def an_action(desk: Database, incident_id: str, **kwargs: object):
    fields: dict[str, object] = {
        "description": "review the night-time check with the family",
        "owner": "coordinator",
        "due_on": MONDAY + timedelta(days=7),
        "actor": "manager",
    }
    fields.update(kwargs)
    return incident_service.add_action(desk, CLOCK, incident_id=incident_id, **fields)  # type: ignore[arg-type]


def test_an_action_is_recorded_against_the_incident(desk: Database) -> None:
    incident = reported(desk)

    action = an_action(desk, incident.id)

    assert action.owner == "coordinator"
    assert incident_service.actions(desk, incident.id) == [action]


def test_an_action_needs_an_owner(desk: Database) -> None:
    incident = reported(desk)

    with pytest.raises(InputError) as caught:
        an_action(desk, incident.id, owner="  ")

    assert "needs an owner" in str(caught.value)


def test_an_action_cannot_be_due_before_the_incident(desk: Database) -> None:
    incident = reported(desk)

    with pytest.raises(InputError) as caught:
        an_action(desk, incident.id, due_on=MONDAY - timedelta(days=1))

    assert "before the incident happened" in str(caught.value)


def test_an_action_is_marked_done_once(desk: Database) -> None:
    incident = reported(desk)
    action = an_action(desk, incident.id)

    done = incident_service.complete_action(
        desk, CLOCK, incident_id=incident.id, action_id=action.id, actor="coordinator"
    )

    assert done.done_on == CLOCK.now().date()
    with pytest.raises(RuleError) as caught:
        incident_service.complete_action(
            desk, CLOCK, incident_id=incident.id, action_id=action.id, actor="coordinator"
        )
    assert "already done" in str(caught.value)


def test_an_incident_with_no_actions_cannot_be_closed(desk: Database) -> None:
    incident = reported(desk)

    with pytest.raises(RuleError) as caught:
        incident_service.close(desk, CLOCK, incident_id=incident.id, actor="manager")

    assert "no actions recorded" in str(caught.value)


def test_an_incident_with_open_actions_cannot_be_closed(desk: Database) -> None:
    incident = reported(desk)
    an_action(desk, incident.id)

    with pytest.raises(RuleError) as caught:
        incident_service.close(desk, CLOCK, incident_id=incident.id, actor="manager")

    assert "still open" in str(caught.value)


def test_an_incident_closes_when_every_action_is_done(desk: Database) -> None:
    incident = reported(desk)
    action = an_action(desk, incident.id)
    incident_service.complete_action(
        desk, CLOCK, incident_id=incident.id, action_id=action.id, actor="coordinator"
    )

    closed = incident_service.close(desk, CLOCK, incident_id=incident.id, actor="manager")

    assert closed.state is IncidentState.CLOSED
    assert closed.closed_by == "manager"
    assert closed.closed_on == CLOCK.now().date()


def test_a_closed_incident_takes_no_more_actions_until_it_is_reopened(desk: Database) -> None:
    incident = reported(desk)
    action = an_action(desk, incident.id)
    incident_service.complete_action(
        desk, CLOCK, incident_id=incident.id, action_id=action.id, actor="coordinator"
    )
    incident_service.close(desk, CLOCK, incident_id=incident.id, actor="manager")

    with pytest.raises(RuleError) as caught:
        an_action(desk, incident.id)
    assert "is closed" in str(caught.value)

    reopened = incident_service.reopen(desk, CLOCK, incident_id=incident.id, actor="manager")
    assert reopened.state is IncidentState.OPEN
    an_action(desk, incident.id)


def test_an_open_incident_is_reported_with_its_age(desk: Database) -> None:
    reported(desk)

    rows = incident_service.open_incidents(desk, as_of=MONDAY + timedelta(days=10))

    assert [(row.client_reference, row.days_open) for row in rows] == [("CLI-0001", 10)]
    assert rows[0].actions_open == 0


def test_a_closed_incident_leaves_the_open_page(desk: Database) -> None:
    incident = reported(desk)
    action = an_action(desk, incident.id)
    incident_service.complete_action(
        desk, CLOCK, incident_id=incident.id, action_id=action.id, actor="coordinator"
    )
    incident_service.close(desk, CLOCK, incident_id=incident.id, actor="manager")

    assert incident_service.open_incidents(desk, as_of=MONDAY + timedelta(days=10)) == []


def test_an_overdue_action_is_counted(desk: Database) -> None:
    incident = reported(desk)
    an_action(desk, incident.id, due_on=MONDAY + timedelta(days=3))

    rows = incident_service.open_incidents(desk, as_of=MONDAY + timedelta(days=10))

    assert rows[0].actions_open == 1
    assert rows[0].actions_overdue == 1


def test_the_oldest_incident_comes_first(desk: Database) -> None:
    first = reported(desk)
    second = incident_service.report(
        desk,
        CLOCK,
        client_id="cli_1",
        category=IncidentCategory.INJURY,
        severity=IncidentSeverity.LOW,
        summary="small graze on the forearm, cleaned and dressed",
        occurred_on=MONDAY + timedelta(days=5),
        actor="carer",
    )

    rows = incident_service.open_incidents(desk, as_of=MONDAY + timedelta(days=10))

    assert [row.incident_id for row in rows] == [first.id, second.id]
