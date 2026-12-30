"""How much of the rota each contract carried, month by month.

The hours are the care delivered in the month it was delivered, so the months are the months the
care happened rather than the months it was invoiced.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_hours_trend
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def test_each_month_is_read_apart(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 12), minutes=300)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 4), minutes=600)

    report = funder_hours_trend.funder_hours_trend(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 1, 1), date(2026, 3, 1)]
    assert [row.delivered_minutes for row in report.rows] == [300, 600]
    assert report.delivered_minutes == 900
    assert report.funders == 1


def test_a_visit_with_no_delivered_care_is_left_out(database: Database, seeded: None) -> None:
    assert funder_hours_trend.funder_hours_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_hours_trend.funder_hours_trend(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "funder-hours-trend", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "funder-hours-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "funder_reference,month,delivered_minutes"
