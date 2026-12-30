"""What kinds of incident happen, and how serious.

A safeguarding review reads the mix rather than the list, so the tests pin the category an
incident is counted under, the severity column it lands in, and the quiet category that
keeps its row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_mix
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


def an_incident(
    database: Database,
    *,
    category: IncidentCategory,
    severity: IncidentSeverity,
    day_on: date = MONDAY,
) -> Incident:
    """One incident recorded on a day."""
    incident = Incident(
        id=f"inc_{category.value}_{severity.value}_{day_on.isoformat()}",
        client_id=CLIENT_ID,
        visit_id=None,
        occurred_on=day_on,
        category=category,
        severity=severity,
        summary="found on the floor",
        action_taken="helped up and called the family",
        reported_by="carer",
        created_at=CLOCK.now(),
    )
    incident_store.insert(database, incident)
    return incident


def test_the_incident_lands_in_its_category_and_severity(database: Database, seeded: None) -> None:
    an_incident(database, category=IncidentCategory.FALL, severity=IncidentSeverity.HIGH)

    mix = incident_mix.incident_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    fall = next(row for row in mix.categories if row.category == "fall")
    assert (fall.low, fall.medium, fall.high) == (0, 0, 1)
    assert mix.incidents == 1
    assert mix.high == 1
    assert mix.high_bp == 10_000


def test_a_quiet_category_keeps_its_row(database: Database, seeded: None) -> None:
    mix = incident_mix.incident_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert {row.category for row in mix.categories} == {
        "fall",
        "medication",
        "safeguarding",
        "injury",
        "other",
    }
    assert mix.incidents == 0
    assert mix.high_bp == 0


def test_an_incident_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_incident(
        database,
        category=IncidentCategory.MEDICATION,
        severity=IncidentSeverity.LOW,
        day_on=date(2026, 4, 6),
    )

    mix = incident_mix.incident_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert mix.incidents == 0


def test_the_busiest_category_comes_first(database: Database, seeded: None) -> None:
    an_incident(database, category=IncidentCategory.FALL, severity=IncidentSeverity.LOW)
    an_incident(
        database,
        category=IncidentCategory.MEDICATION,
        severity=IncidentSeverity.LOW,
        day_on=date(2026, 3, 17),
    )
    an_incident(
        database,
        category=IncidentCategory.MEDICATION,
        severity=IncidentSeverity.MEDIUM,
        day_on=date(2026, 3, 18),
    )

    mix = incident_mix.incident_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert mix.categories[0].category == "medication"
    assert mix.categories[0].incidents == 2


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_mix.incident_mix(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "incidents-by-type", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert payload["incidents"] == 0
    assert len(payload["categories"]) == 5


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incidents-by-type",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "category,low,medium,high,total"
    assert len(out.splitlines()) == 6
