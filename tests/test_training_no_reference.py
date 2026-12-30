"""Courses with no certificate number."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training_no_reference
from rotessa.specs.enums import TrainingCourse
from rotessa.store import trainings as training_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_course(database: Database, *, reference: str) -> None:
    """One course for the seeded carer."""
    training_store.insert(
        database,
        training_store.to_record(
            {
                "id": "trn_one",
                "carer_id": CARER_ID,
                "course": str(TrainingCourse.MOVING_AND_HANDLING),
                "completed_on": "2026-01-05",
                "expires_on": "2027-01-05",
                "provider": "in house",
                "reference": reference,
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
            }
        ),
    )


def test_a_course_with_no_number_is_listed(database: Database, seeded: None) -> None:
    before = training_no_reference.training_no_reference(database).courses
    a_course(database, reference="")

    report = training_no_reference.training_no_reference(database)

    assert report.courses == before + 1
    assert any(row.completed_on.isoformat() == "2026-01-05" for row in report.rows)


def test_a_numbered_course_is_left_out(database: Database, seeded: None) -> None:
    before = training_no_reference.training_no_reference(database).courses
    a_course(database, reference="MH-2026-11")

    assert training_no_reference.training_no_reference(database).courses == before


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-no-reference")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-no-reference", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,carer_name,course,completed_on"
