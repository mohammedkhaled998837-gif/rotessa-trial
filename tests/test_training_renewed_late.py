"""Courses renewed only after the old certificate had run out."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_renewed_late
from rotessa.errors import InputError
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from rotessa.store.records import Training
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_training(
    database: Database, *, training_id: str, completed_on: date, expires_on: date | None
) -> None:
    """One safeguarding certificate for the seeded carer."""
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


def test_a_renewal_after_the_expiry_is_listed(database: Database, seeded: None) -> None:
    a_training(
        database, training_id="trn_old", completed_on=date(2025, 1, 5), expires_on=date(2026, 1, 5)
    )
    a_training(
        database,
        training_id="trn_new",
        completed_on=date(2026, 1, 20),
        expires_on=date(2027, 1, 20),
    )

    report = training_renewed_late.training_renewed_late(database, **WINDOW)

    assert report.late == 1
    assert report.rows[0].expired_on == date(2026, 1, 5)
    assert report.rows[0].gap_days == 15


def test_a_renewal_before_the_expiry_is_left_out(database: Database, seeded: None) -> None:
    a_training(
        database, training_id="trn_old", completed_on=date(2025, 1, 5), expires_on=date(2026, 2, 5)
    )
    a_training(
        database,
        training_id="trn_new",
        completed_on=date(2026, 1, 20),
        expires_on=date(2027, 1, 20),
    )

    assert training_renewed_late.training_renewed_late(database, **WINDOW).rows == ()


def test_a_first_certificate_is_not_a_renewal(database: Database, seeded: None) -> None:
    a_training(
        database,
        training_id="trn_first",
        completed_on=date(2026, 1, 20),
        expires_on=date(2027, 1, 20),
    )

    report = training_renewed_late.training_renewed_late(database, **WINDOW)

    assert report.rows == ()
    assert report.renewals == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        training_renewed_late.training_renewed_late(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "training-renewed-late", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "training-renewed-late",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,course,expired_on,renewed_on,gap_days"
