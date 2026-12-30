"""What an hour of care costs to deliver: pay over the care it delivered.

The figure is only honest if both sides are the same care, so the tests pin the month
each side is counted in, a month that was paid for and not delivered, and the two ways
the report is read - one window at a time, and month by month.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import unit_cost
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def a_week_of_care(database: Database, seeded: None) -> None:
    """An hour of care delivered on the first Monday of March."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)


def test_the_cost_of_an_hour_is_the_pay_over_the_minutes_delivered(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    payload = json_ok(capsys, "report", "unit-cost", "--from", "2026-03-01", "--to", "2026-03-31")

    assert payload["delivered_minutes"] > 0
    assert payload["cost_cents"] > 0
    assert (
        payload["cost_per_hour_cents"] == payload["cost_cents"] * 60 // payload["delivered_minutes"]
    )


def test_a_month_that_was_paid_for_and_not_delivered_keeps_its_row(
    database: Database, seeded: None
) -> None:
    months = unit_cost.unit_cost_by_month(database, start=date(2026, 3, 1), end=date(2026, 4, 30))

    assert [month.month_start for month in months] == [date(2026, 3, 1), date(2026, 4, 1)]
    assert all(month.cost_cents == 0 for month in months)
    assert all(month.cost_per_hour_cents == 0 for month in months)


def test_care_with_no_pay_yet_costs_nothing_yet(database: Database, a_week_of_care: None) -> None:
    figure = unit_cost.unit_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert figure.delivered_minutes == 60
    assert figure.cost_cents == 0
    assert figure.cost_per_hour_cents == 0


def test_the_hour_is_counted_in_the_month_the_care_was_delivered(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    rows = json_ok(
        capsys, "report", "unit-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--by-month"
    )

    assert [row["month"] for row in rows] == ["2026-03"]
    assert rows[0]["delivered_minutes"] > 0
    assert rows[0]["cost_cents"] > 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        unit_cost.unit_cost(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(
        capsys, "report", "unit-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "line,value"
    assert out.splitlines()[1].startswith("cost,")
    assert out.splitlines()[3].startswith("cost_per_hour,")


def test_the_month_view_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(
        capsys,
        "report",
        "unit-cost",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,cost,delivered_minutes,cost_per_hour"
    assert out.splitlines()[1].startswith("2026-03,")


def test_the_table_says_what_an_hour_came_to(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(
        capsys, "report", "unit-cost", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "Cost of a delivered hour" in out
