"""Incidents that say nothing about what happened."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_no_summary
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_incident(database: Database, *, incident_id: str, summary: str) -> None:
    """One incident, with whatever was written about what happened."""
    incident_store.insert(
        database,
        Incident(
            id=incident_id,
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=date(2026, 1, 6),
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.HIGH,
            summary=summary,
            action_taken="helped up and rang the daughter",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )


def test_an_incident_with_no_summary_is_listed(database: Database, seeded: None) -> None:
    an_incident(database, incident_id="inc_silent", summary=" ")

    report = incident_no_summary.incident_no_summary(database, **WINDOW)

    assert [row.incident_id for row in report.rows] == ["inc_silent"]
    assert report.rows[0].severity == "high"
    assert report.recorded == 1


def test_an_incident_with_a_summary_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, incident_id="inc_told", summary="found on the bathroom floor")

    report = incident_no_summary.incident_no_summary(database, **WINDOW)

    assert report.rows == ()
    assert report.recorded == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_no_summary.incident_no_summary(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-no-summary", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incident-no-summary",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "incident_id,client_reference,occurred_on,category,severity,state"
    )
