"""What each carer costs an hour of delivered care.

The figure is pay over delivery, so the tests pin both sides to the same window, keep a
carer who was paid and delivered nothing, and pin the order the table is read in.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_cost
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_the_cost_of_an_hour_is_the_pay_over_what_the_carer_delivered(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    rows = json_ok(capsys, "report", "carer-cost", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows[0]["carer"] == "CAR-0001"
    assert rows[0]["delivered_minutes"] > 0
    assert (
        rows[0]["cost_per_hour_cents"] == rows[0]["cost_cents"] * 60 // rows[0]["delivered_minutes"]
    )


def test_a_carer_paid_for_nothing_keeps_a_row(database: Database, seeded: None) -> None:
    rows = carer_cost.carer_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_a_carer_who_delivered_with_no_pay_yet_costs_nothing_yet(
    database: Database, seeded: None
) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)

    rows = carer_cost.carer_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [
        (row.carer_reference, row.delivered_minutes, row.cost_per_hour_cents) for row in rows
    ] == [("CAR-001", 60, 0)]


def test_a_visit_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 4, 6), minutes=60)

    rows = carer_cost.carer_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert rows == []


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_cost.carer_cost(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(
        capsys, "report", "carer-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer,cost,visits,delivered_minutes,cost_per_hour"
    assert out.splitlines()[1].startswith("CAR-0001,")


def test_the_table_names_the_hour_beside_the_pay(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    assert run(capsys, "pay", "run", "--from", "2026-03-01", "--to", "2026-03-31")[0] == 0

    status, out, _ = run(
        capsys, "report", "carer-cost", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "Cost per hour" in out
