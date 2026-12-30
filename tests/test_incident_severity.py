"""How serious each month's incidents were.

An incident is read against the month it happened in, and the share is of that month's incidents.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_severity
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_incident(database: Database, *, suffix: str, on: date, severity: IncidentSeverity) -> None:
    """One incident for the seeded client."""
    incident_store.insert(
        database,
        Incident(
            id=f"inc_{suffix}",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=on,
            category=IncidentCategory.FALL,
            severity=severity,
            summary="found on the floor",
            action_taken="helped up",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )


def test_the_month_carries_its_own_severity_mix(database: Database, seeded: None) -> None:
    an_incident(database, suffix="a", on=date(2026, 1, 4), severity=IncidentSeverity.HIGH)
    an_incident(database, suffix="b", on=date(2026, 1, 9), severity=IncidentSeverity.LOW)
    an_incident(database, suffix="c", on=date(2026, 1, 20), severity=IncidentSeverity.LOW)
    an_incident(database, suffix="d", on=date(2026, 1, 26), severity=IncidentSeverity.LOW)

    report = incident_severity.incident_severity(database, **WINDOW)

    january = report.months[0]
    assert (january.incidents, january.high, january.low) == (4, 1, 3)
    assert january.high_share == 0.25
    assert january.clients == 1


def test_a_month_with_no_incident_has_no_share(database: Database, seeded: None) -> None:
    an_incident(database, suffix="e", on=date(2026, 1, 7), severity=IncidentSeverity.MEDIUM)

    report = incident_severity.incident_severity(database, **WINDOW)

    assert report.months[1].high_share is None
    assert report.months[0].medium == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_severity.incident_severity(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-severity", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "incident-severity", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,incidents,high,medium,low,clients,high_share"
