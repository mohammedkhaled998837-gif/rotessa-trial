"""Which incidents carry no action.

An incident counts when it happened in the window and the action record holds nothing for it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_no_action
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_incident(database: Database, *, suffix: str, on: date, severity: IncidentSeverity) -> str:
    """One incident for the seeded client."""
    incident_id = f"inc_{suffix}"
    incident_store.insert(
        database,
        Incident(
            id=incident_id,
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=on,
            category=IncidentCategory.FALL,
            severity=severity,
            summary="recorded",
            action_taken="none needed",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )
    return incident_id


def an_action(database: Database, *, incident_id: str) -> None:
    """One action promised for an incident."""
    incident_store.insert_action(
        database,
        IncidentAction(
            id="act_one",
            incident_id=incident_id,
            description="grab rail fitted",
            owner="manager",
            due_on=date(2026, 2, 1),
            done_on=None,
            done_by=None,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_an_incident_with_nothing_promised_is_counted(database: Database, seeded: None) -> None:
    bare = an_incident(database, suffix="a", on=date(2026, 1, 5), severity=IncidentSeverity.HIGH)
    covered = an_incident(database, suffix="b", on=date(2026, 1, 6), severity=IncidentSeverity.LOW)
    an_action(database, incident_id=covered)

    report = incident_no_action.incident_no_action(database, **WINDOW)

    assert report.incidents == 1
    assert report.rows[0].incident_id == bare
    assert report.high == 1


def test_an_incident_with_an_action_is_not_counted(database: Database, seeded: None) -> None:
    covered = an_incident(database, suffix="c", on=date(2026, 1, 7), severity=IncidentSeverity.LOW)
    an_action(database, incident_id=covered)

    report = incident_no_action.incident_no_action(database, **WINDOW)

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_no_action.incident_no_action(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-no-action", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incident-no-action",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("incident_id,client_reference,occurred_on,category,severity")
