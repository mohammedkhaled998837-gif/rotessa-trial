"""Visits delivered on training that had already expired."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_with_lapsed_training
from rotessa.errors import InputError
from rotessa.specs.enums import TrainingCourse, VisitState
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_training(
    database: Database, *, training_id: str, completed_on: date, expires_on: date | None
) -> None:
    """One course for the seeded carer, with or without an expiry."""
    training_store.insert(
        database,
        Training(
            id=training_id,
            carer_id=CARER_ID,
            course=TrainingCourse.SAFEGUARDING,
            completed_on=completed_on,
            expires_on=expires_on,
            provider="in house",
            reference="",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_visit_after_the_expiry_is_listed(database: Database, seeded: None) -> None:
    a_training(
        database, training_id="trn_1", completed_on=date(2025, 1, 10), expires_on=date(2026, 1, 5)
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    report = visit_with_lapsed_training.visit_with_lapsed_training(database, **WINDOW)

    assert report.lapses == 1
    assert report.rows[0].course == "safeguarding"
    assert report.rows[0].expired_on == date(2026, 1, 5)
    assert report.rows[0].days_lapsed == 4


def test_a_visit_before_the_expiry_is_left_out(database: Database, seeded: None) -> None:
    a_training(
        database, training_id="trn_2", completed_on=date(2025, 1, 10), expires_on=date(2026, 6, 1)
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    assert visit_with_lapsed_training.visit_with_lapsed_training(database, **WINDOW).rows == ()


def test_a_renewal_before_the_visit_clears_the_lapse(database: Database, seeded: None) -> None:
    a_training(
        database, training_id="trn_3", completed_on=date(2025, 1, 10), expires_on=date(2026, 1, 5)
    )
    a_training(
        database, training_id="trn_4", completed_on=date(2026, 1, 6), expires_on=date(2027, 1, 6)
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    assert visit_with_lapsed_training.visit_with_lapsed_training(database, **WINDOW).rows == ()


def test_a_course_with_no_expiry_never_lapses(database: Database, seeded: None) -> None:
    a_training(database, training_id="trn_5", completed_on=date(2025, 1, 10), expires_on=None)
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 9), state=VisitState.COMPLETED)

    assert visit_with_lapsed_training.visit_with_lapsed_training(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_with_lapsed_training.visit_with_lapsed_training(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-with-lapsed-training",
            "--from",
            "2026-01-01",
            "--to",
            "2026-01-31",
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
        "visit-with-lapsed-training",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,carer_reference,client_reference,visit_date,course,expired_on,days_lapsed"
    )
