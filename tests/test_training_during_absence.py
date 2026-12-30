"""Courses recorded on a day the carer was away."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_during_absence
from rotessa.specs.enums import AbsenceKind, TrainingCourse
from rotessa.store import absences as absence_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Absence, Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_absence(database: Database, *, starts_on: date, ends_on: date | None) -> None:
    """A stretch the carer was away."""
    absence_store.insert(
        database,
        Absence(
            id="abs_a",
            carer_id=CARER_ID,
            kind=AbsenceKind.SICKNESS,
            starts_on=starts_on,
            ends_on=ends_on,
            reason="flu",
            return_to_work_on=None,
            interviewed_by="",
            interview_notes="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def a_course(database: Database, *, training_id: str, completed_on: date) -> None:
    """One course for the seeded carer, sat on whatever day it is given."""
    training_store.insert(
        database,
        Training(
            id=training_id,
            carer_id=CARER_ID,
            course=TrainingCourse.MOVING_AND_HANDLING,
            completed_on=completed_on,
            expires_on=date(2027, 3, 10),
            provider="in-house",
            reference="TR-13",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_course_sat_inside_the_absence_is_listed(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 13))
    a_course(database, training_id="trn_a", completed_on=date(2026, 3, 11))

    report = training_during_absence.training_during_absence(database, **WINDOW)

    assert [row.training_id for row in report.rows] == ["trn_a"]
    assert report.rows[0].kind == "sickness"


def test_a_course_sat_outside_the_absence_is_left_out(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 9), ends_on=date(2026, 3, 13))
    a_course(database, training_id="trn_b", completed_on=date(2026, 3, 20))

    assert training_during_absence.training_during_absence(database, **WINDOW).rows == ()


def test_an_absence_still_open_covers_the_later_days(database: Database, seeded: None) -> None:
    an_absence(database, starts_on=date(2026, 3, 9), ends_on=None)
    a_course(database, training_id="trn_c", completed_on=date(2026, 3, 25))

    assert len(training_during_absence.training_during_absence(database, **WINDOW).rows) == 1


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "training-during-absence",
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
        "training-during-absence",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "training_id,carer_reference,course,completed_on,starts_on,ends_on,kind"
    )
