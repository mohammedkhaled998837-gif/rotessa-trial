"""Which promised incident actions are past their due day.

An action is overdue when it has no done date and its due day is before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import action_overdue
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_incident(database: Database) -> str:
    """One incident for the seeded client."""
    incident_store.insert(
        database,
        Incident(
            id="inc_act",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=date(2025, 11, 1),
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.HIGH,
            summary="found on the floor",
            action_taken="helped up",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )
    return "inc_act"


def an_action(
    database: Database,
    *,
    incident_id: str,
    suffix: str,
    due_on: date,
    done_on: date | None = None,
    owner: str = "manager",
) -> None:
    """One action promised for an incident."""
    incident_store.insert_action(
        database,
        IncidentAction(
            id=f"act_{suffix}",
            incident_id=incident_id,
            description="grab rail fitted",
            owner=owner,
            due_on=due_on,
            done_on=done_on,
            done_by=None if done_on is None else owner,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_an_action_with_no_done_date_past_its_day_is_overdue(
    database: Database, seeded: None
) -> None:
    incident_id = an_incident(database)
    an_action(database, incident_id=incident_id, suffix="a", due_on=date(2025, 12, 1))
    an_action(
        database,
        incident_id=incident_id,
        suffix="b",
        due_on=date(2025, 12, 1),
        done_on=date(2025, 12, 2),
    )

    report = action_overdue.action_overdue(database, as_of=date(2026, 3, 1))

    assert report.actions == 1
    assert report.rows[0].overdue_days == 90
    assert report.rows[0].client_reference
    assert report.owners == 1


def test_an_action_still_ahead_is_not_overdue(database: Database, seeded: None) -> None:
    incident_id = an_incident(database)
    an_action(database, incident_id=incident_id, suffix="c", due_on=date(2026, 4, 1))

    report = action_overdue.action_overdue(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.oldest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "action-overdue", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "action-overdue", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "action_id,incident_id,client_reference,owner,due_on,overdue_days"
    )
