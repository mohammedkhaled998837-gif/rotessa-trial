"""Active clients whose care has no evacuation plan on file."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_no_peep
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_peep(database: Database) -> None:
    """One evacuation plan for the seeded client."""
    peep_store.replace(
        database,
        peep_store.to_record(
            {
                "id": "pep_one",
                "client_id": CLIENT_ID,
                "exits": "front door, two steps",
                "key_access": "keysafe by the door",
                "lives_alone": True,
                "contact_name": "Ada",
                "contact_phone": "07700900000",
                "mobility_needs": "walking frame",
                "reviewed_on": "2026-01-05",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_an_active_client_with_no_plan_is_listed(database: Database, seeded: None) -> None:
    report = client_no_peep.client_no_peep(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.active_clients == 1
    assert report.share == 100.0


def test_a_client_with_a_plan_is_left_out(database: Database, seeded: None) -> None:
    a_peep(database)

    assert client_no_peep.client_no_peep(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-no-peep")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-no-peep", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,funder_reference"
