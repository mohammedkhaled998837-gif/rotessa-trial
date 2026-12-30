"""Incident actions due before the incident happened."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_action_due_before_incident
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_incident(database: Database, *, occurred_on: date) -> None:
    """One open incident on the seeded client."""
    incident_store.insert(
        database,
        Incident(
            id="inc_a",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=occurred_on,
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.HIGH,
            summary="found on the floor",
            action_taken="called the GP",
            reported_by="desk",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )


def an_action(database: Database, *, action_id: str, due_on: date) -> None:
    """One thing the agency said it would do."""
    incident_store.insert_action(
        database,
        IncidentAction(
            id=action_id,
            incident_id="inc_a",
            description="replace the bedside mat",
            owner="desk",
            due_on=due_on,
            done_on=None,
            done_by=None,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_an_action_due_before_the_incident_is_listed(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 12))
    an_action(database, action_id="act_a", due_on=date(2026, 3, 5))

    report = incident_action_due_before_incident.incident_action_due_before_incident(
        database, **WINDOW
    )

    assert [row.action_id for row in report.rows] == ["act_a"]
    assert report.rows[0].days_early == 7


def test_an_action_due_after_the_incident_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 5))
    an_action(database, action_id="act_b", due_on=date(2026, 3, 12))

    assert (
        incident_action_due_before_incident.incident_action_due_before_incident(
            database, **WINDOW
        ).rows
        == ()
    )


def test_an_action_due_on_the_incident_day_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 9))
    an_action(database, action_id="act_c", due_on=date(2026, 3, 9))

    assert (
        incident_action_due_before_incident.incident_action_due_before_incident(
            database, **WINDOW
        ).rows
        == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "incident-action-due-before-incident",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incident-action-due-before-incident",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "action_id,incident_id,client_reference,occurred_on,due_on,owner"
    )
