"""Which clients incidents happen to.

One client with six falls is a care plan to rewrite; the same six across six clients is a
training problem, and only the client can tell the two apart.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_clients
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_incident(
    database: Database, *, occurred_on: date, severity: IncidentSeverity = IncidentSeverity.LOW
) -> None:
    """One incident against the seeded client."""
    incident_store.insert(
        database,
        Incident(
            id=f"inc_{occurred_on.isoformat()}_{severity.value}",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=occurred_on,
            category=IncidentCategory.FALL,
            severity=severity,
            summary="found on the floor",
            action_taken="checked over",
            reported_by="carer",
            created_at=CLOCK.now(),
        ),
    )


def test_a_client_with_two_incidents_reads_as_one_row(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 2))
    an_incident(database, occurred_on=date(2026, 3, 9), severity=IncidentSeverity.HIGH)

    report = incident_clients.incident_clients(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.clients[0]
    assert (row.incidents, row.serious) == (2, 1)
    assert row.serious_bp == 5_000
    assert row.last_on == date(2026, 3, 9)
    assert report.serious == 1


def test_the_most_incidents_read_first(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 2))

    report = incident_clients.incident_clients(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.clients[0].client_reference == "CLI-0001"


def test_an_incident_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 2, 2))

    report = incident_clients.incident_clients(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.clients == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_clients.incident_clients(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-clients", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "incident-clients", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,name,incidents,serious,last_on"]
