"""
Who joined the team, month by month. A carer joins on the day the record was created; there
is no date a carer left, only the status, so the leavers are a figure of today rather than a
month.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_movement
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Carer
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def a_carer(
    database: Database,
    *,
    reference: str,
    joined_on: datetime,
    status: CarerStatus = CarerStatus.ACTIVE,
) -> None:
    """A carer who joined on a day."""
    carer_store.insert(
        database,
        Carer(
            id=f"car_{reference}",
            reference=reference,
            name=f"Carer {reference}",
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=900,
            pay_rate_cents=1_500,
            status=status,
            created_at=joined_on,
            updated_at=joined_on,
        ),
    )


def test_each_month_counts_its_joiners(database: Database, seeded: None) -> None:
    a_carer(database, reference="CAR-002", joined_on=datetime(2026, 1, 6, tzinfo=timezone.utc))
    a_carer(database, reference="CAR-003", joined_on=datetime(2026, 2, 3, tzinfo=timezone.utc))

    report = carer_movement.carer_movement(database, **WINDOW)

    assert [row.joined for row in report.rows] == [1, 1, 1]
    assert [row.on_books for row in report.rows] == [1, 2, 3]
    assert report.joined == 3
    assert report.active == 3


def test_a_carer_who_has_left_is_counted_as_inactive(database: Database, seeded: None) -> None:
    a_carer(
        database,
        reference="CAR-004",
        joined_on=datetime(2026, 1, 6, tzinfo=timezone.utc),
        status=CarerStatus.INACTIVE,
    )

    report = carer_movement.carer_movement(database, **WINDOW)

    assert report.inactive == 1
    assert report.active == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_movement.carer_movement(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "carer-movement", "--from", "2026-01-01", "--to", "2026-03-31")

    assert len(rows) == 3
    assert rows[0]["on_books"] == 0


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "carer-movement",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,joined,on_books"
