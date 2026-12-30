"""Certificates whose own dates cannot be true."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_impossible_dates
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
AS_OF = date(2026, 3, 16)


def a_training(
    database: Database,
    *,
    training_id: str,
    completed_on: date,
    expires_on: date | None,
    course: TrainingCourse = TrainingCourse.SAFEGUARDING,
) -> None:
    """One certificate, dated as given."""
    training_store.insert(
        database,
        Training(
            id=training_id,
            carer_id=CARER_ID,
            course=course,
            completed_on=completed_on,
            expires_on=expires_on,
            provider="in house",
            reference="",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_certificate_dated_ahead_is_listed(database: Database, seeded: None) -> None:
    ahead = AS_OF.replace(year=AS_OF.year + 1)
    a_training(database, training_id="trn_ahead", completed_on=ahead, expires_on=None)

    report = training_impossible_dates.training_impossible_dates(database, as_of=AS_OF)

    assert [row.training_id for row in report.rows] == ["trn_ahead"]
    assert report.rows[0].what_is_wrong == "dated after today"


def test_a_certificate_expiring_before_it_was_earned_is_listed(
    database: Database, seeded: None
) -> None:
    a_training(
        database,
        training_id="trn_backwards",
        completed_on=date(2026, 1, 10),
        expires_on=date(2026, 1, 10),
    )

    report = training_impossible_dates.training_impossible_dates(database, as_of=AS_OF)

    assert report.rows[0].what_is_wrong == "expires on or before the day it was earned"


def test_a_sound_certificate_is_left_out(database: Database, seeded: None) -> None:
    a_training(
        database,
        training_id="trn_ok",
        completed_on=date(2025, 1, 10),
        expires_on=date(2026, 1, 10),
    )

    assert training_impossible_dates.training_impossible_dates(database, as_of=AS_OF).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "training-impossible-dates"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-impossible-dates", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "training_id,carer_reference,course,completed_on,expires_on,problem"
    )
