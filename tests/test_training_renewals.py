"""The certificates that fall due soon: what counts, and what does not.

The list exists so a course can still be booked, so the tests pin the window it reads, the
certificate that has already lapsed (which is a gap, not a renewal), and the order it is read
in.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training as training_service
from rotessa.domain import training_renewals
from rotessa.errors import InputError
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
    expires_on: date = AS_OF + timedelta(days=10),
) -> None:
    """A certificate that lapses on a day."""
    training_service.record(
        database,
        CLOCK,
        carer_id=CARER_ID,
        course=course,
        completed_on=date(2025, 6, 1),
        expires_on=expires_on,
        actor="coordinator",
    )


def test_a_certificate_inside_the_window_is_a_renewal(database: Database, seeded: None) -> None:
    a_certificate(database)

    rows = training_renewals.training_renewals(database, as_of=AS_OF, days=30)

    assert [(row.carer_reference, row.course, row.days_left) for row in rows] == [
        ("CAR-001", "safeguarding", 10)
    ]


def test_a_certificate_beyond_the_window_is_not_yet(database: Database, seeded: None) -> None:
    a_certificate(database, expires_on=AS_OF + timedelta(days=90))

    rows = training_renewals.training_renewals(database, as_of=AS_OF, days=30)

    assert rows == []


def test_a_certificate_that_lapsed_is_a_gap_not_a_renewal(database: Database, seeded: None) -> None:
    a_certificate(database, expires_on=AS_OF - timedelta(days=5))

    rows = training_renewals.training_renewals(database, as_of=AS_OF, days=30)

    assert rows == []


def test_the_soonest_lapse_comes_first(database: Database, seeded: None) -> None:
    a_certificate(
        database, course=TrainingCourse.SAFEGUARDING, expires_on=AS_OF + timedelta(days=20)
    )
    a_certificate(database, course=TrainingCourse.FIRST_AID, expires_on=AS_OF + timedelta(days=3))

    rows = training_renewals.training_renewals(database, as_of=AS_OF, days=30)

    assert [row.course for row in rows] == ["first_aid", "safeguarding"]


def test_a_negative_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        training_renewals.training_renewals(database, as_of=AS_OF, days=-1)


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "training-renewals", "--as-of", "2026-03-02", "--days", "30")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "training-renewals", "--as-of", "2026-03-02", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "carer,name,course,expires_on,days_left"
