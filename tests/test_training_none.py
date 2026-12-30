"""Which active carers have no training on record at all.

A carer counts when they are active on the books and the training record holds nothing for them.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_none
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Carer
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_untrained_carer(database: Database) -> None:
    """A second carer on the books with nothing on the training record."""
    carer_store.insert(
        database,
        Carer(
            id="car_2",
            reference="CAR-0002",
            name="Sam Okoro",
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=900,
            pay_rate_cents=1_500,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_carer_with_nothing_on_record_is_counted(database: Database, seeded: None) -> None:
    an_untrained_carer(database)

    report = training_none.training_none(database)

    assert report.carers_on_books == 2
    assert report.carers == 1
    assert report.rows[0].carer_reference == "CAR-0002"
    assert report.share == 0.5


def test_the_seeded_carer_with_a_course_is_not_counted(database: Database, seeded: None) -> None:
    report = training_none.training_none(database)

    assert report.rows == ()
    assert report.share == 0.0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-none")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-none", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference"
