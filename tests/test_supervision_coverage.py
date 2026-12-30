"""
How much of the team had a supervision conversation, month by month. The carers are the ones
on the books at the end of the month, counted from the day each was taken on.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_coverage
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, EmploymentType, SupervisionKind
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Carer, Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def a_second_carer(database: Database) -> str:
    """A carer who was on the books before the window opened."""
    now = CLOCK.now()
    carer_store.insert(
        database,
        Carer(
            id="car_2",
            reference="CAR-002",
            name="Second Carer",
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=900,
            pay_rate_cents=1_500,
            status=CarerStatus.ACTIVE,
            created_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
            updated_at=now,
        ),
    )
    return "car_2"


def a_supervision(
    database: Database, *, held_on: date, carer_id: str = CARER_ID, key: str = "1"
) -> None:
    """One supervision conversation."""
    supervision_store.insert(
        database,
        Supervision(
            id=f"sup_{key}",
            carer_id=carer_id,
            kind=SupervisionKind.ONE_TO_ONE,
            held_on=held_on,
            supervisor="manager",
            notes="",
            next_due_on=held_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_coverage_is_the_team_that_had_one(database: Database, seeded: None) -> None:
    a_supervision(database, held_on=date(2026, 3, 5))

    report = supervision_coverage.supervision_coverage(database, **WINDOW)

    assert report.rows[0].conversations == 1
    assert report.rows[0].carers_supervised == 1
    assert report.rows[0].carers_on_books == 1
    assert report.rows[0].covered_bp == 10_000
    assert report.conversations == 1


def test_a_carer_who_joined_later_is_not_counted_earlier(database: Database, seeded: None) -> None:
    a_second_carer(database)
    a_supervision(database, held_on=date(2026, 1, 10))
    a_supervision(database, held_on=date(2026, 3, 10), key="2")

    report = supervision_coverage.supervision_coverage(database, **WINDOW)

    january = report.rows[0]
    march = report.rows[1]
    assert january.carers_on_books == 1
    assert january.covered_bp == 10_000
    assert march.carers_on_books == 2
    assert march.covered_bp == 5_000


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_coverage.supervision_coverage(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-coverage", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "supervision-coverage",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "month,conversations,carers_supervised,carers_on_books,covered_bp"
    )
