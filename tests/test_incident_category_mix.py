"""What kind of incident each month held.

An incident is read against the month it happened in, and one client with four incidents is not four
clients.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import incident_category_mix
from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_incident(database: Database, *, suffix: str, on: date, category: IncidentCategory) -> None:
    """One incident for the seeded client."""
    incident_store.insert(
        database,
        Incident(
            id=f"inc_{suffix}",
            client_id=CLIENT_ID,
            visit_id=None,
            occurred_on=on,
            category=category,
            severity=IncidentSeverity.LOW,
            summary="recorded",
            action_taken="none needed",
            reported_by="carer",
            created_at=CLOCK.now(),
            state=IncidentState.OPEN,
        ),
    )


def test_the_month_is_read_by_kind(database: Database, seeded: None) -> None:
    an_incident(database, suffix="a", on=date(2026, 1, 4), category=IncidentCategory.FALL)
    an_incident(database, suffix="b", on=date(2026, 1, 5), category=IncidentCategory.FALL)
    an_incident(database, suffix="c", on=date(2026, 1, 9), category=IncidentCategory.MEDICATION)

    report = incident_category_mix.incident_category_mix(database, **WINDOW)

    january = report.months[0]
    assert january.incidents == 3
    assert january.clients == 1
    assert january.worst_category == "fall"
    assert dict(january.categories)["fall"] == 2


def test_a_month_with_no_incident_has_no_kind(database: Database, seeded: None) -> None:
    an_incident(database, suffix="d", on=date(2026, 1, 7), category=IncidentCategory.INJURY)

    report = incident_category_mix.incident_category_mix(database, **WINDOW)

    assert report.months[1].worst_category is None
    assert report.incidents == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        incident_category_mix.incident_category_mix(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "incident-category-mix", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "incident-category-mix",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,category,incidents,clients"
