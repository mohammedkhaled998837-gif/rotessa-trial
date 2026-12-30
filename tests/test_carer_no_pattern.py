"""Carers who have recorded no day they cannot work."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_no_pattern
from rotessa.domain import carers as carer_rules
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_a_carer_with_no_pattern_is_listed(database: Database, seeded: None) -> None:
    report = carer_no_pattern.carer_no_pattern(database)

    assert [row.carer_reference for row in report.rows] == ["CAR-001"]
    assert report.carers == 1


def test_a_carer_with_a_pattern_day_is_left_out(database: Database, seeded: None) -> None:
    carer_rules.add_pattern(
        database, CLOCK, carer_id=CARER_ID, weekday=2, note="school run", actor="manager"
    )

    assert carer_no_pattern.carer_no_pattern(database).rows == ()


def test_an_inactive_carer_is_not_counted(database: Database, seeded: None) -> None:
    carer_store.update(database, CARER_ID, {"status": str(CarerStatus.INACTIVE)})

    report = carer_no_pattern.carer_no_pattern(database)

    assert report.rows == ()
    assert report.active_carers == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "carer-no-pattern"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "carer-no-pattern", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("carer_reference,carer_name,contracted_minutes_per_week,skills")
