"""Which carer courses run out soon.

A course is due when its expiry falls after the day the report is run and inside the horizon.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_due
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_training(
    database: Database,
    *,
    suffix: str,
    course: TrainingCourse,
    completed_on: date,
    expires_on: date | None,
) -> None:
    """One course the seeded carer did."""
    training_store.insert(
        database,
        Training(
            id=f"trn_{suffix}",
            carer_id=CARER_ID,
            course=course,
            completed_on=completed_on + timedelta(days=ord(suffix[0])),
            expires_on=expires_on,
            provider="college",
            reference=f"REF-{suffix}",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_course_inside_the_horizon_is_named(database: Database, seeded: None) -> None:
    a_training(
        database,
        suffix="a",
        course=TrainingCourse.FIRST_AID,
        completed_on=date(2023, 3, 20),
        expires_on=date(2026, 3, 20),
    )

    report = training_due.training_due(database, as_of=date(2026, 3, 1), horizon_days=30)

    assert report.courses == 1
    assert report.rows[0].days_left == 19
    assert report.rows[0].course == "first_aid"


def test_a_course_outside_the_horizon_is_not_named(database: Database, seeded: None) -> None:
    a_training(
        database,
        suffix="b",
        course=TrainingCourse.FIRST_AID,
        completed_on=date(2024, 6, 1),
        expires_on=date(2027, 6, 1),
    )

    report = training_due.training_due(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_a_course_already_gone_is_not_counted_as_due(database: Database, seeded: None) -> None:
    a_training(
        database,
        suffix="c",
        course=TrainingCourse.MEDICATION,
        completed_on=date(2024, 1, 1),
        expires_on=date(2026, 2, 1),
    )

    report = training_due.training_due(database, as_of=date(2026, 3, 1))

    assert report.rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-due", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-due", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,course,expires_on,days_left"
