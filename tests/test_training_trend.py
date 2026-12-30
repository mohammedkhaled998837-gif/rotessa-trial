"""How much training was completed, month by month.

The month is the month the certificate was completed, and a certificate is counted once however many
carers share the course.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_trend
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
    database: Database, *, completed_on: date, course: TrainingCourse, key: str = "1"
) -> None:
    """One completed certificate."""
    training_store.insert(
        database,
        Training(
            id=f"trn_{key}",
            carer_id=CARER_ID,
            course=course,
            completed_on=completed_on,
            expires_on=None,
            provider="in-house",
            reference="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_each_month_is_added_up_apart(database: Database, seeded: None) -> None:
    a_training(
        database,
        completed_on=date(2026, 1, 15),
        course=TrainingCourse.SAFEGUARDING,
        key="1",
    )
    a_training(database, completed_on=date(2026, 1, 20), course=TrainingCourse.FIRST_AID, key="2")
    a_training(database, completed_on=date(2026, 3, 2), course=TrainingCourse.SAFEGUARDING, key="3")

    report = training_trend.training_trend(database, **WINDOW)

    january = next(row for row in report.rows if row.month_start == date(2026, 1, 1))
    assert january.certificates == 2
    assert january.courses == 2
    assert january.carers == 1
    assert date(2026, 3, 1) in [row.month_start for row in report.rows]
    assert report.certificates == 4


def test_a_window_with_no_training_has_no_rows(database: Database, seeded: None) -> None:
    quiet = {"start": date(2025, 1, 1), "end": date(2025, 3, 31)}

    assert training_trend.training_trend(database, **quiet).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        training_trend.training_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-trend", "--from", "2026-01-01", "--to", "2026-03-31")

    assert sum(row["certificates"] for row in rows) == 1


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "training-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,certificates,carers,courses"
