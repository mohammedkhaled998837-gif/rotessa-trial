"""Which carer courses run out in each month.

Courses are counted against the month they expire in, and a carer is counted once per month.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_expiry
from rotessa.errors import InputError
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def a_training(
    database: Database,
    *,
    suffix: str,
    course: TrainingCourse,
    expires_on: date | None,
    completed_on: date = date(2025, 3, 1),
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


def test_courses_are_counted_against_the_month_they_run_out(
    database: Database, seeded: None
) -> None:
    a_training(
        database, suffix="a", course=TrainingCourse.SAFEGUARDING, expires_on=date(2026, 2, 3)
    )
    a_training(database, suffix="b", course=TrainingCourse.FIRST_AID, expires_on=date(2026, 2, 20))
    a_training(database, suffix="c", course=TrainingCourse.MEDICATION, expires_on=date(2026, 3, 2))

    report = training_expiry.training_expiry(database, **WINDOW)

    assert [month.courses for month in report.months] == [0, 2, 1]
    assert report.months[1].carers == 1
    assert report.months[1].worst_kind in {"first_aid", "safeguarding"}
    assert report.courses == 3


def test_a_course_with_no_expiry_is_not_counted(database: Database, seeded: None) -> None:
    a_training(database, suffix="d", course=TrainingCourse.FIRST_AID, expires_on=None)

    report = training_expiry.training_expiry(database, **WINDOW)

    assert report.courses == 0
    assert report.months[0].worst_kind is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        training_expiry.training_expiry(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "training-expiry", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02", "2026-03"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "training-expiry", "--from", "2026-01-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,course,courses,carers"
