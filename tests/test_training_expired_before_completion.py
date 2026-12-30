"""Courses that ran out before they were completed."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_expired_before_completion
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_course(
    database: Database, *, training_id: str, completed_on: date, expires_on: date | None
) -> None:
    """One course for the seeded carer, with whatever dates it is given."""
    training_store.insert(
        database,
        Training(
            id=training_id,
            carer_id=CARER_ID,
            course=TrainingCourse.MOVING_AND_HANDLING,
            completed_on=completed_on,
            expires_on=expires_on,
            provider="in-house",
            reference="TR-12",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_course_that_ran_out_before_it_was_completed_is_listed(
    database: Database, seeded: None
) -> None:
    a_course(
        database,
        training_id="trn_a",
        completed_on=date(2026, 3, 10),
        expires_on=date(2026, 3, 3),
    )

    report = training_expired_before_completion.training_expired_before_completion(
        database, **WINDOW
    )

    assert [row.training_id for row in report.rows] == ["trn_a"]
    assert report.rows[0].days_short == 7


def test_a_course_that_runs_out_after_it_was_completed_is_left_out(
    database: Database, seeded: None
) -> None:
    a_course(
        database,
        training_id="trn_b",
        completed_on=date(2026, 3, 10),
        expires_on=date(2027, 3, 10),
    )

    assert (
        training_expired_before_completion.training_expired_before_completion(
            database, **WINDOW
        ).rows
        == ()
    )


def test_a_course_with_no_expiry_is_left_out(database: Database, seeded: None) -> None:
    a_course(database, training_id="trn_c", completed_on=date(2026, 3, 10), expires_on=None)

    assert (
        training_expired_before_completion.training_expired_before_completion(
            database, **WINDOW
        ).rows
        == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "training-expired-before-completion",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "training-expired-before-completion",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "training_id,carer_reference,course,completed_on,expires_on,days_short"
    )
