"""Whether each client gets the visits their plan asks for.

Three long visits are not five short ones, so the tests pin the promised visits a week, the
delivered count, and the client whose plan asks for nothing.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_frequency
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_the_plan_is_the_promise_for_one_week(database: Database, seeded: None) -> None:
    rows = visit_frequency.visit_frequency(database, start=MONDAY, end=MONDAY)

    assert rows == []


def test_a_delivered_visit_counts_against_the_promise(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    payload = json_ok(
        capsys, "report", "visit-frequency", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert payload[0]["client"] == "CLI-0001"
    assert payload[0]["planned_visits"] == 1
    assert payload[0]["delivered_visits"] == 1
    assert payload[0]["delivered_bp"] == 10_000


def test_a_week_with_no_delivery_is_a_zero(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "visit-frequency", "--from", "2026-03-02", "--to", "2026-03-08"
    )

    assert payload[0]["delivered_visits"] == 0
    assert payload[0]["delivered_bp"] == 0


def test_two_weeks_double_the_promise(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    payload = json_ok(
        capsys, "report", "visit-frequency", "--from", "2026-03-02", "--to", "2026-03-15"
    )

    assert payload[0]["planned_visits"] == 2


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_frequency.visit_frequency(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-frequency", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client,planned_visits,delivered_visits,delivered_percent"
    assert out.splitlines()[1] == "CLI-0001,1,0,0.00"
