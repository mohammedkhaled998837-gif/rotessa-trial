"""How long each carer has stayed, and what they delivered while they were here.

The stay comes from the day the carer was taken on and the work from the care they delivered in
the window, priced at the rate in force on each delivery day.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_tenure
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from rotessa.store.records import Carer
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_carer(
    database: Database,
    *,
    reference: str,
    joined_on: datetime,
    status: CarerStatus = CarerStatus.ACTIVE,
    pay_rate_cents: int = 1_500,
) -> None:
    """A carer who was taken on a while ago, or who has left."""
    carer_store.insert(
        database,
        Carer(
            id=f"car_{reference}",
            reference=reference,
            name=f"Carer {reference}",
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=900,
            pay_rate_cents=pay_rate_cents,
            status=status,
            created_at=joined_on,
            updated_at=joined_on,
        ),
    )


def test_the_stay_is_counted_from_the_day_the_carer_joined(
    database: Database, seeded: None
) -> None:
    a_carer(database, reference="CAR-900", joined_on=datetime(2025, 3, 16, tzinfo=timezone.utc))

    report = carer_tenure.carer_tenure(database, **WINDOW)

    stays = {row.carer_reference: row for row in report.rows}
    assert stays["CAR-900"].months == 12
    assert stays["CAR-900"].joined_on == date(2025, 3, 16)


def test_a_month_that_is_not_complete_does_not_count() -> None:
    assert carer_tenure.months_between(date(2026, 1, 20), date(2026, 3, 19)) == 1
    assert carer_tenure.months_between(date(2026, 1, 20), date(2026, 3, 20)) == 2


def test_the_delivered_care_is_priced_at_the_carers_rate(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=300)

    report = carer_tenure.carer_tenure(database, **WINDOW)

    stay = next(row for row in report.rows if row.carer_reference == "CAR-001")
    assert stay.delivered_minutes == 300
    assert stay.pay_cents == 7_500
    assert report.delivered_minutes == 300
    assert report.pay_cents == 7_500


def test_a_carer_who_has_left_is_counted_separately(database: Database, seeded: None) -> None:
    a_carer(
        database,
        reference="CAR-901",
        joined_on=datetime(2024, 3, 16, tzinfo=timezone.utc),
        status=CarerStatus.INACTIVE,
    )

    report = carer_tenure.carer_tenure(database, **WINDOW)

    assert [row.carer_reference for row in report.leavers] == ["CAR-901"]
    assert report.leaver_median_months == 24
    assert len(report.active) == 1


def test_the_longest_serving_carer_comes_first(database: Database, seeded: None) -> None:
    a_carer(database, reference="CAR-902", joined_on=datetime(2024, 3, 16, tzinfo=timezone.utc))

    report = carer_tenure.carer_tenure(database, **WINDOW)

    assert [row.carer_reference for row in report.rows] == ["CAR-902", "CAR-001"]
    assert report.median_months == 12


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_tenure.carer_tenure(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "carer-tenure", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["carer_reference"] for row in rows] == ["CAR-0001"]
    assert rows[0]["status"] == "active"


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "carer-tenure", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,status,joined_on,months,delivered_minutes,pay_cents"
    )
