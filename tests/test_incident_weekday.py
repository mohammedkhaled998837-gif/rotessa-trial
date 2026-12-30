"""Which day of the week incidents happen on, and how serious they are.

The day counted is the day the incident happened, so a Monday spent writing up the weekend
belongs to the weekend, and the quiet days keep their rows.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_weekday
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
    """One incident on a day."""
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


def test_an_incident_lands_on_its_weekday(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 3, 8), severity=IncidentSeverity.HIGH)

    report = incident_weekday.incident_weekday(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    counted = {day.weekday: day for day in report.days}
    assert counted["Sunday"].incidents == 1
    assert counted["Sunday"].high == 1
    assert counted["Sunday"].high_bp == 10_000
    assert report.high == 1


def test_the_quiet_days_keep_their_rows(database: Database, seeded: None) -> None:
    report = incident_weekday.incident_weekday(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert [day.weekday for day in report.days] == [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    assert report.incidents == 0


def test_the_window_bounds_which_incidents_count(database: Database, seeded: None) -> None:
    an_incident(database, occurred_on=date(2026, 2, 28))
    an_incident(database, occurred_on=date(2026, 3, 2))

    report = incident_weekday.incident_weekday(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.incidents == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_weekday.incident_weekday(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-weekday", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows[0] == {
        "weekday": "Monday",
        "low": 0,
        "medium": 0,
        "high": 0,
        "incidents": 0,
    }


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "incident-weekday", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "weekday,low,medium,high"
    assert out.splitlines()[1] == "Monday,0,0,0"
