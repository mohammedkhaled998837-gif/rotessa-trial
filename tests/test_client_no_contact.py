"""Active clients with nobody marked to ring."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_no_contact
from rotessa.store import contacts as contact_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_contact(database: Database, *, is_emergency: bool) -> None:
    """One contact for the seeded client."""
    contact_store.insert(
        database,
        contact_store.to_record(
            {
                "id": "con_one",
                "client_id": CLIENT_ID,
                "name": "Ada Mensah",
                "relationship": "daughter",
                "telephone": "07700900000",
                "is_emergency": is_emergency,
                "note": "",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_an_active_client_with_no_contact_is_listed(database: Database, seeded: None) -> None:
    report = client_no_contact.client_no_contact(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].contacts == 0
    assert report.share == 100.0


def test_a_client_with_an_emergency_contact_is_left_out(database: Database, seeded: None) -> None:
    a_contact(database, is_emergency=True)

    assert client_no_contact.client_no_contact(database).rows == ()


def test_a_non_emergency_contact_still_counts_as_nobody_to_ring(
    database: Database, seeded: None
) -> None:
    a_contact(database, is_emergency=False)

    report = client_no_contact.client_no_contact(database)

    assert report.clients == 1
    assert report.rows[0].contacts == 1


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-no-contact")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-no-contact", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,funder_reference,contacts"
