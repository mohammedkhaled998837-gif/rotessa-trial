"""Courses recorded with no expiry date, so no renewal can ever be chased."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_no_expiry
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_course(database: Database, *, expires_on: date | None) -> None:
    """One course for the seeded carer."""
    training_store.insert(
        database,
        training_store.to_record(
            {
                "id": "trn_one",
                "carer_id": CARER_ID,
                "course": str(TrainingCourse.MOVING_AND_HANDLING),
                "completed_on": "2026-01-05",
                "expires_on": None if expires_on is None else expires_on.isoformat(),
                "provider": "in house",
                "reference": "",
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_a_course_with_no_expiry_is_listed(database: Database, seeded: None) -> None:
    before = training_no_expiry.training_no_expiry(database).courses
    a_course(database, expires_on=None)

    report = training_no_expiry.training_no_expiry(database)

    assert report.courses == before + 1
    assert any(row.completed_on == date(2026, 1, 5) for row in report.rows)
    assert report.rows[0].carer_reference == "CAR-001"


def test_a_course_with_an_expiry_is_left_out(database: Database, seeded: None) -> None:
    before = training_no_expiry.training_no_expiry(database).courses
    a_course(database, expires_on=date(2027, 1, 5))

    report = training_no_expiry.training_no_expiry(database)

    assert report.courses == before
    assert not any(row.completed_on == date(2026, 1, 5) for row in report.rows)


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-no-expiry")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-no-expiry", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,course,completed_on"
