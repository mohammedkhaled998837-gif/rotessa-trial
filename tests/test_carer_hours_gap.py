"""
The contracted hours against the delivered ones, month by month. The contracted side is each
carer's week scaled to the days of the month and counted from the day the carer was taken
on.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carer_hours_gap
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def test_each_month_promises_its_own_hours(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 12), minutes=600)

    report = carer_hours_gap.carer_hours_gap(database, **WINDOW)

    assert len(report.rows) == 3
    january = report.rows[0]
    assert january.delivered_minutes == 600
    assert january.contracted_minutes == 0
    assert january.gap_minutes == 600


def test_a_carer_who_joined_later_was_not_contracted_earlier(
    database: Database, seeded: None
) -> None:
    report = carer_hours_gap.carer_hours_gap(database, **WINDOW)

    assert report.rows[0].contracted_minutes == 0
    assert report.rows[-1].contracted_minutes > 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        carer_hours_gap.carer_hours_gap(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "carer-hours-gap", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert len(rows) == 3


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "carer-hours-gap",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,contracted_minutes,delivered_minutes,gap_minutes,gap_bp")
