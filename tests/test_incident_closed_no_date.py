"""Incidents closed with no closing day."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_closed_no_date
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_incident(
    database: Database, *, incident_id: str, state: IncidentState, closed_on: date | None
) -> None:
    """One incident on the desk, in whatever closing state it is given."""
    incident_store.insert(
        database,
        Incident(
            id=incident_id,
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=date(2026, 3, 8),
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.MEDIUM,
            summary="found on the floor beside the bed",
            action_taken="called the daughter and the GP",
            reported_by="desk",
            created_at=CLOCK.now(),
            state=state,
            closed_on=closed_on,
            closed_by=None if closed_on is None else "desk",
        ),
    )


def test_a_closed_incident_with_no_closing_day_is_listed(database: Database, seeded: None) -> None:
    an_incident(database, incident_id="inc_a", state=IncidentState.CLOSED, closed_on=None)

    report = incident_closed_no_date.incident_closed_no_date(database, **WINDOW)

    assert [row.incident_id for row in report.rows] == ["inc_a"]
    assert report.incidents == 1


def test_a_closed_incident_with_a_closing_day_is_left_out(database: Database, seeded: None) -> None:
    an_incident(
        database,
        incident_id="inc_b",
        state=IncidentState.CLOSED,
        closed_on=date(2026, 3, 12),
    )

    assert incident_closed_no_date.incident_closed_no_date(database, **WINDOW).rows == ()


def test_an_open_incident_with_no_closing_day_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, incident_id="inc_c", state=IncidentState.OPEN, closed_on=None)

    assert incident_closed_no_date.incident_closed_no_date(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "incident-closed-no-date",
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
        "incident-closed-no-date",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "incident_id,client_reference,occurred_on,severity"
