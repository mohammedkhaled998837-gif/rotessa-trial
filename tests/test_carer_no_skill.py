"""Active carers holding no skill at all."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_no_skill
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Carer
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_carer(database: Database) -> None:
    """A second carer, with nothing on their skill list."""
    carer_store.insert(
        database,
        Carer(
            id="car_two",
            reference="CAR-002",
            name="Rosa Nkemelu",
            employment_type=EmploymentType.BANK,
            contracted_minutes_per_week=600,
            pay_rate_cents=1500,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_an_active_carer_with_no_skill_is_listed(database: Database, seeded: None) -> None:
    a_carer(database)

    report = carer_no_skill.carer_no_skill(database)

    assert [row.carer_reference for row in report.rows] == ["CAR-002"]
    assert report.active_carers == 2
    assert report.share == 50.0


def test_a_carer_with_a_skill_is_left_out(database: Database, seeded: None) -> None:
    carer_store.add_skill(database, CARER_ID, "moving")

    assert carer_no_skill.carer_no_skill(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "carer-no-skill")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "carer-no-skill", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name"
