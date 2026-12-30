"""Active clients with no number to ring them on."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_no_telephone
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_an_active_client_with_no_number_is_listed(database: Database, seeded: None) -> None:
    report = client_no_telephone.client_no_telephone(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.share == 100.0


def test_a_client_with_a_number_is_left_out(database: Database, seeded: None) -> None:
    client_store.update_client(database, CLIENT_ID, {"telephone": "07700900000"})

    assert client_no_telephone.client_no_telephone(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-no-telephone")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-no-telephone", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,funder_reference"
