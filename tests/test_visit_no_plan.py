"""Visits delivered without a plan line behind them."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_no_plan
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def test_a_visit_with_no_plan_line_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 5), state=VisitState.COMPLETED, minutes=45)

    report = visit_no_plan.visit_no_plan(database, **WINDOW)

    assert report.visits == 1
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.minutes == 60


def test_a_cancelled_visit_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 6), state=VisitState.CANCELLED)

    assert visit_no_plan.visit_no_plan(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_no_plan.visit_no_plan(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "visit-no-plan", "--from", "2026-01-01", "--to", "2026-01-31")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-no-plan", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "visit_id,client_reference,visit_date,window,minutes,state"
