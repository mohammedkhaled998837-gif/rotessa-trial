"""Who is carrying the open incident actions.

An action is open when it has no done date as of the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import action_owner_load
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
            id="inc_load",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=date(2025, 11, 1),
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.LOW,
            summary="recorded",
            action_taken="none needed",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )
    return "inc_load"


def an_action(
    database: Database,
    *,
    suffix: str,
    due_on: date,
    owner: str,
    done_on: date | None = None,
) -> None:
    """One action promised for the incident."""
    incident_store.insert_action(
        database,
        IncidentAction(
            id=f"act_{suffix}",
            incident_id="inc_load",
            description="grab rail fitted",
            owner=owner,
            due_on=due_on,
            done_on=done_on,
            done_by=None if done_on is None else owner,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_open_actions_are_counted_against_their_owner(database: Database, seeded: None) -> None:
    an_incident(database)
    an_action(database, suffix="a", due_on=date(2025, 12, 1), owner="manager")
    an_action(database, suffix="b", due_on=date(2026, 4, 1), owner="manager")
    an_action(
        database,
        suffix="c",
        due_on=date(2025, 12, 1),
        owner="manager",
        done_on=date(2025, 12, 3),
    )

    report = action_owner_load.action_owner_load(database, as_of=date(2026, 3, 1))

    assert report.owners == 1
    row = report.rows[0]
    assert row.open_actions == 2
    assert row.overdue == 1
    assert row.oldest_days_late == 90


def test_an_owner_with_everything_done_is_not_counted(database: Database, seeded: None) -> None:
    an_incident(database)
    an_action(
        database,
        suffix="d",
        due_on=date(2026, 1, 1),
        owner="carer",
        done_on=date(2026, 1, 2),
    )

    report = action_owner_load.action_owner_load(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.open_actions == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "action-owner-load", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "action-owner-load", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "owner,open_actions,overdue,oldest_days_late"
