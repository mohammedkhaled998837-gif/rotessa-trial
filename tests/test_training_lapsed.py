"""Which carers are carrying a course that has run out.

A course counts as lapsed when its expiry is on or before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_lapsed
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
    """One course a carer did."""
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


def test_a_course_past_its_expiry_is_counted_lapsed(database: Database, seeded: None) -> None:
    a_training(
        database,
        suffix="a",
        course=TrainingCourse.FIRST_AID,
        completed_on=date(2024, 3, 1),
        expires_on=date(2025, 3, 1),
    )

    report = training_lapsed.training_lapsed(database, as_of=date(2026, 3, 1))

    assert report.courses == 1
    assert report.carers == 1
    assert report.rows[0].course == "first_aid"
    assert report.rows[0].lapsed_days == 365


def test_a_refresher_already_done_is_not_counted(database: Database, seeded: None) -> None:
    a_training(
        database,
        suffix="b",
        course=TrainingCourse.FIRST_AID,
        completed_on=date(2024, 3, 1),
        expires_on=date(2025, 3, 1),
    )
    a_training(
        database,
        suffix="c",
        course=TrainingCourse.FIRST_AID,
        completed_on=date(2025, 6, 1),
        expires_on=date(2027, 6, 1),
    )

    report = training_lapsed.training_lapsed(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.longest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-lapsed", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-lapsed", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,course,expired_on,lapsed_days"
