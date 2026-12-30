"""Which active carers have no record of a given course.

A carer counts when they are active on the books and no record of the course names them.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_missing
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_training(database: Database, *, course: TrainingCourse) -> None:
    """One course the seeded carer did."""
    training_store.insert(
        database,
        Training(
            id="trn_one",
            carer_id=CARER_ID,
            course=course,
            completed_on=date(2025, 6, 1),
            expires_on=date(2027, 6, 1),
            provider="college",
            reference="REF-1",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_carer_with_no_record_of_the_course_is_counted(database: Database, seeded: None) -> None:
    report = training_missing.training_missing(database, course=TrainingCourse.SAFEGUARDING)

    assert report.carers_on_books == 1
    assert report.carers == 1
    assert report.course == "safeguarding"
    assert report.share == 1.0


def test_a_carer_who_did_the_course_is_not_counted(database: Database, seeded: None) -> None:
    a_training(database, course=TrainingCourse.SAFEGUARDING)

    report = training_missing.training_missing(database, course=TrainingCourse.SAFEGUARDING)

    assert report.rows == ()
    assert report.share == 0.0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-missing", "--course", "safeguarding")

    assert [row["carer_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-missing", "--course", "safeguarding", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference"
