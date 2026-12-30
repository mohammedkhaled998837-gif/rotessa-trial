"""What an hour of each carer's work cost in pay, month by month.

The pay is the delivered minutes at the rate in force on each delivery day, which is the way the pay
run is built.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_cost_trend
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def test_each_month_is_priced_apart(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 12), minutes=600)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 4), minutes=300)

    report = carer_cost_trend.carer_cost_trend(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 1, 1), date(2026, 3, 1)]
    assert [row.cost_per_hour_cents for row in report.rows] == [1_500, 1_500]
    assert report.pay_cents == 22_500


def test_a_window_with_no_care_has_no_rows(database: Database, seeded: None) -> None:
    assert carer_cost_trend.carer_cost_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_cost_trend.carer_cost_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "carer-cost-trend", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "carer-cost-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,month,delivered_minutes,pay_cents,cost_per_hour_cents"
    )
