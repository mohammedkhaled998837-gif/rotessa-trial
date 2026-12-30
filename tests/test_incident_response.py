"""How long an incident stays open.

A month is read as a cohort: the incidents that occurred in it and how many of those have
been closed, so a backlog in one month cannot make another look slow.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_response
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_incident(database: Database, *, occurred_on: date, closed_on: date | None) -> None:
    """One incident, closed or still open."""
    incident_store.insert(
        database,
        Incident(
            id=f"inc_{occurred_on.isoformat()}",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=occurred_on,
            category=IncidentCategory.FALL,
            severity=IncidentSeverity.LOW,
            summary="found on the floor",
            action_taken="checked over",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.CLOSED if closed_on else IncidentState.OPEN,
            closed_on=closed_on,
            closed_by="manager" if closed_on else None,
        ),
    )


def test_a_closed_incident_counts_its_days(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 2), closed_on=date(2026, 3, 9))

    trend = incident_response.incident_response(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    month = trend.months[0]
    assert (month.incidents, month.closed, month.open) == (1, 1, 0)
    assert month.average_days == 7


def test_an_open_incident_is_counted_as_open(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 2), closed_on=None)

    trend = incident_response.incident_response(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert trend.months[0].open == 1
    assert trend.months[0].average_days == 0
    assert trend.open == 1


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    trend = incident_response.incident_response(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [month.month_start.isoformat()[:7] for month in trend.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert trend.incidents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_response.incident_response(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-response", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == [
        {
            "month": "2026-03",
            "incidents": 0,
            "closed": 0,
            "open": 0,
            "average_days": 0,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "incident-response", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,incidents,closed,open,closed_days,average_days"
    assert out.splitlines()[1] == "2026-03,0,0,0,0,0"
