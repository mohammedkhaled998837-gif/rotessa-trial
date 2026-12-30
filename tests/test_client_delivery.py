"""What each client's plan asks for against what the rota delivered.

The promise and the delivery have to be the same weeks, so the tests pin the plan's
weekly minutes multiplied by the weeks the window touches, the completed visits as the
delivery, and the client whose plan asks for nothing.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_delivery
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_the_plan_is_the_promise_and_the_visits_are_the_delivery(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "client-delivery", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert payload[0]["client"] == "CLI-0001"
    assert payload[0]["planned_minutes"] == 60
    assert payload[0]["delivered_minutes"] == 0
    assert payload[0]["delivery_bp"] == 0


def test_a_week_that_delivered_its_plan_is_a_hundred_percent(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    payload = json_ok(
        capsys, "report", "client-delivery", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert payload[0]["delivered_minutes"] == 60
    assert payload[0]["delivery_bp"] == 10_000


def test_the_window_counts_each_week_it_touches_once(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "client-delivery", "--from", "2026-03-02", "--to", "2026-03-15"
    )

    assert payload[0]["planned_minutes"] == 120


def test_a_client_with_no_plan_is_left_out(database: Database, seeded: None) -> None:
    """The seeded desk has a client and no plan, so there is no promise to measure."""
    rows = client_delivery.client_delivery(database, start=date(2026, 1, 1), end=date(2026, 1, 31))

    assert rows == []


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_delivery.client_delivery(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-delivery", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client,planned_minutes,delivered_minutes,missing_minutes,delivery_percent"
    )
    assert out.splitlines()[1] == "CLI-0001,60,0,60,0.00"


def test_the_table_says_what_arrived_across_the_window(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-delivery", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert status == 0
    assert "0 of 60 minutes delivered" in out
