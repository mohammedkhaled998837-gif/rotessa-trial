"""Incidents recorded for clients whose care has ended."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_after_client_left
from rotessa.errors import InputError
from rotessa.specs.enums import (
    ClientStatus,
    IncidentCategory,
    IncidentSeverity,
    IncidentState,
)
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_incident(database: Database, *, incident_id: str) -> None:
    """One incident for the seeded client."""
    incident_store.insert(
        database,
        Incident(
            id=incident_id,
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=date(2026, 1, 6),
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.MEDIUM,
            summary="slipped getting out of the chair",
            action_taken="checked over, no injury",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )


def test_an_incident_for_a_client_who_left_is_listed(database: Database, seeded: None) -> None:
    client_store.update_client(database, CLIENT_ID, {"status": str(ClientStatus.CLOSED)})
    an_incident(database, incident_id="inc_left")

    report = incident_after_client_left.incident_after_client_left(database, **WINDOW)

    assert [row.incident_id for row in report.rows] == ["inc_left"]
    assert report.rows[0].client_status == "closed"
    assert report.recorded == 1


def test_an_incident_for_an_active_client_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, incident_id="inc_live")

    report = incident_after_client_left.incident_after_client_left(database, **WINDOW)

    assert report.rows == ()
    assert report.recorded == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_after_client_left.incident_after_client_left(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "incident-after-client-left",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incident-after-client-left",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "incident_id,client_reference,client_status,occurred_on,category,severity,state"
    )
