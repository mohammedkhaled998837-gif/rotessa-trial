"""Which incidents are still open, and how long they have been open.

An incident is open when it has no closing date on or before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_open
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_incident(
    database: Database,
    *,
    suffix: str,
    on: date,
    closed_on: date | None = None,
    severity: IncidentSeverity = IncidentSeverity.LOW,
) -> None:
    """One incident for the seeded client, open or closed."""
    incident_store.insert(
        database,
        Incident(
            id=f"inc_{suffix}",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=on,
            category=IncidentCategory.FALL,
            severity=severity,
            summary="recorded",
            action_taken="none needed",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN if closed_on is None else IncidentState.CLOSED,
            closed_on=closed_on,
            closed_by=None if closed_on is None else "manager",
        ),
    )


def test_an_incident_without_a_closing_date_is_counted_open(
    database: Database, seeded: None
) -> None:
    an_incident(database, suffix="a", on=date(2026, 1, 10), severity=IncidentSeverity.HIGH)
    an_incident(database, suffix="b", on=date(2026, 1, 12), closed_on=date(2026, 1, 20))

    report = incident_open.incident_open(database, as_of=date(2026, 3, 1))

    assert report.incidents == 1
    assert report.high == 1
    assert report.rows[0].open_days == 50
    assert report.clients == 1


def test_a_closed_incident_is_not_counted(database: Database, seeded: None) -> None:
    an_incident(database, suffix="c", on=date(2026, 2, 1), closed_on=date(2026, 2, 2))

    report = incident_open.incident_open(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.oldest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "incident-open", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "incident-open", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "incident_id,client_reference,occurred_on,category,severity,open_days"
    )
