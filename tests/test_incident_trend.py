"""How many incidents happen a month, and how many were serious.

A review compares months, so the tests pin the month an incident is counted in, the severity
column it lands in, and the quiet month that keeps its row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_trend
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))


def an_incident(
    database: Database, *, day_on: date, severity: IncidentSeverity = IncidentSeverity.LOW
) -> None:
    """One incident recorded on a day."""
    incident_store.insert(
        database,
        Incident(
            id=f"inc_{day_on.isoformat()}_{severity.value}",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=day_on,
            category=IncidentCategory.FALL,
            severity=severity,
            summary="found on the floor",
            action_taken="helped up",
            reported_by="carer",
            created_at=CLOCK.now(),
        ),
    )


def test_an_incident_is_counted_in_its_own_month(database: Database, seeded: None) -> None:
    an_incident(database, day_on=date(2026, 2, 10), severity=IncidentSeverity.HIGH)

    rows = incident_trend.incident_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [(row.month_start.isoformat()[:7], row.incidents) for row in rows] == [
        ("2026-01", 0),
        ("2026-02", 1),
        ("2026-03", 0),
    ]
    assert rows[1].high == 1
    assert rows[1].high_bp == 10_000


def test_a_month_with_nothing_in_it_keeps_its_row(database: Database, seeded: None) -> None:
    rows = incident_trend.incident_trend(database, start=date(2026, 1, 1), end=date(2026, 4, 30))

    assert len(rows) == 4
    assert all(row.incidents == 0 for row in rows)


def test_an_incident_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_incident(database, day_on=date(2026, 6, 10))

    rows = incident_trend.incident_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert sum(row.incidents for row in rows) == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_trend.incident_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "incident-trend", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "incident-trend", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,low,medium,high,total,serious_percent"
