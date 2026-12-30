"""How many carers hold each mandatory course, and how many have let it lapse.

An inspection reads the courses one at a time, so the tests pin the state each carer's
certificate is in, the course a carer never did counted against them, and the course with
the fewest current carers coming first.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training as training_service
from rotessa.domain import training_by_course
from rotessa.specs.enums import TrainingCourse
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
AS_OF = date(2026, 4, 20)


def a_certificate(
    database: Database,
    *,
    course: TrainingCourse = TrainingCourse.SAFEGUARDING,
    completed_on: date = date(2026, 1, 5),
    expires_on: date | None = date(2027, 1, 5),
) -> None:
    """A course a carer has done."""
    training_service.record(
        database,
        CLOCK,
        carer_id=CARER_ID,
        course=course,
        completed_on=completed_on,
        expires_on=expires_on,
        actor="coordinator",
    )


def test_a_carers_certificate_is_counted_under_its_course(database: Database, seeded: None) -> None:
    a_certificate(database)

    rows = training_by_course.training_by_course(database, as_of=AS_OF)

    safeguarding = next(row for row in rows if row.course == "safeguarding")
    assert safeguarding.current == 1
    assert safeguarding.lapsed == 0


def test_a_lapsed_certificate_is_a_gap(database: Database, seeded: None) -> None:
    a_certificate(
        database,
        completed_on=date(2025, 1, 5),
        expires_on=date(2026, 1, 5),
    )

    rows = training_by_course.training_by_course(database, as_of=AS_OF)

    safeguarding = next(row for row in rows if row.course == "safeguarding")
    assert safeguarding.expired == 1
    assert safeguarding.covered_bp == 0


def test_a_certificate_inside_its_last_month_is_expiring(database: Database, seeded: None) -> None:
    a_certificate(
        database,
        completed_on=date(2025, 5, 1),
        expires_on=AS_OF + timedelta(days=10),
    )

    rows = training_by_course.training_by_course(database, as_of=AS_OF)

    safeguarding = next(row for row in rows if row.course == "safeguarding")
    assert safeguarding.expiring == 1
    assert safeguarding.covered_bp == 10_000


def test_a_course_the_carer_never_did_is_counted_against_them(
    database: Database, seeded: None
) -> None:
    rows = training_by_course.training_by_course(database, as_of=AS_OF)

    assert rows, "the matrix has a cell for every mandatory course"
    # The seeded carer holds moving and handling; every other course is a gap.
    by_course = {row.course: row for row in rows}
    assert by_course["moving_and_handling"].current == 1
    assert all(
        row.missing == 1 for course, row in by_course.items() if course != "moving_and_handling"
    )


def test_the_weakest_course_comes_first(database: Database, seeded: None) -> None:
    a_certificate(database, course=TrainingCourse.SAFEGUARDING)

    rows = training_by_course.training_by_course(database, as_of=AS_OF)

    assert rows[0].course != "safeguarding"
    assert rows[-1].course == "safeguarding"


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-by-course", "--as-of", "2026-03-02")

    assert rows
    assert {"course", "current", "expiring", "expired", "missing", "covered_bp"} == set(rows[0])


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-by-course", "--as-of", "2026-03-02", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "course,current,expiring,expired,missing,covered_percent"
