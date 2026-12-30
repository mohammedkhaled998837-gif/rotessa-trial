"""Clients whose address has no postcode."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_no_postcode
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_a_client_with_an_address_and_no_postcode_is_listed(
    database: Database, seeded: None
) -> None:
    client_store.update_client(
        database,
        CLIENT_ID,
        {"address_line1": "4 Mill Lane", "city": "Leeds", "postcode": None},
    )

    report = client_no_postcode.client_no_postcode(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].city == "Leeds"


def test_a_client_with_a_postcode_is_left_out(database: Database, seeded: None) -> None:
    client_store.update_client(
        database,
        CLIENT_ID,
        {"address_line1": "6 Mill Lane", "postcode": "LS1 4AB"},
    )

    assert client_no_postcode.client_no_postcode(database).rows == ()


def test_a_client_with_no_street_is_not_counted_here(database: Database, seeded: None) -> None:
    client_store.update_client(database, CLIENT_ID, {"address_line1": None, "postcode": None})

    report = client_no_postcode.client_no_postcode(database)

    assert report.rows == ()
    assert report.addressed_clients == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "client-no-postcode"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-no-postcode", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,funder_reference,address_line1,city"
    )
