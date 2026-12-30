"""Incidents closed before the day they happened."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_closed_early
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_incident(
    database: Database, *, incident_id: str, occurred_on: date, closed_on: date | None
) -> None:
    """One incident with whatever dates are given."""
    incident_store.insert(
        database,
        Incident(
            id=incident_id,
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=occurred_on,
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.HIGH,
            summary="found on the floor by the bed",
            action_taken="checked over, doctor called",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.CLOSED if closed_on is not None else IncidentState.OPEN,
            closed_on=closed_on,
            closed_by="manager" if closed_on is not None else None,
        ),
    )


def test_an_incident_closed_before_it_happened_is_listed(database: Database, seeded: None) -> None:
    an_incident(
        database,
        incident_id="inc_1",
        occurred_on=date(2026, 1, 10),
        closed_on=date(2026, 1, 8),
    )

    report = incident_closed_early.incident_closed_early(database, **WINDOW)

    assert [row.incident_id for row in report.rows] == ["inc_1"]
    assert report.rows[0].days_backwards == 2
    assert report.high == 1


def test_an_incident_closed_after_it_happened_is_left_out(database: Database, seeded: None) -> None:
    an_incident(
        database,
        incident_id="inc_2",
        occurred_on=date(2026, 1, 10),
        closed_on=date(2026, 1, 12),
    )

    assert incident_closed_early.incident_closed_early(database, **WINDOW).rows == ()


def test_an_open_incident_is_not_read(database: Database, seeded: None) -> None:
    an_incident(database, incident_id="inc_3", occurred_on=date(2026, 1, 10), closed_on=None)

    assert incident_closed_early.incident_closed_early(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_closed_early.incident_closed_early(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-closed-early", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incident-closed-early",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "incident_id,client_reference,occurred_on,closed_on,days_backwards,severity"
    )
