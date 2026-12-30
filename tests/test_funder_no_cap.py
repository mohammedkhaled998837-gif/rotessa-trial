"""Active funders with no weekly minutes agreed."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_no_cap
from rotessa.store import parties as funder_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_a_funder_with_no_cap_is_listed(database: Database, seeded: None) -> None:
    funder_store.update_funder(database, FUNDER_ID, {"funded_minutes_per_week": None})

    report = funder_no_cap.funder_no_cap(database)

    assert report.funders == 1
    assert report.rows[0].funder_reference == "FUN-001"
    assert report.rows[0].clients == 1


def test_a_funder_with_a_cap_is_left_out(database: Database, seeded: None) -> None:
    assert funder_no_cap.funder_no_cap(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "funder-no-cap")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "funder-no-cap", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "funder_reference,funder_name,clients"
