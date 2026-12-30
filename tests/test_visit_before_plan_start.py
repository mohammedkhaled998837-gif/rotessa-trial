"""Visits dated before the plan began."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_before_plan_start
from rotessa.specs.enums import PlanState, VisitState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_plan(database: Database, *, starts_on: date) -> None:
    """The client's plan, starting on whatever day it is given."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="plan_early",
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=starts_on,
            ends_on=None,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_visit_before_the_plan_started_is_listed(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 10))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 4), state=VisitState.ASSIGNED, minutes=60)

    report = visit_before_plan_start.visit_before_plan_start(database, **WINDOW)

    assert [row.visit_date for row in report.rows] == [date(2026, 3, 4)]
    assert report.rows[0].days_early == 6


def test_a_visit_on_the_first_plan_day_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 10))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 10), state=VisitState.ASSIGNED, minutes=60)

    assert visit_before_plan_start.visit_before_plan_start(database, **WINDOW).rows == ()


def test_a_cancelled_visit_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 10))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 4), state=VisitState.CANCELLED, minutes=60)

    assert visit_before_plan_start.visit_before_plan_start(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-before-plan-start",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visit-before-plan-start",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,visit_date,client_reference,plan_starts_on,days_early,minutes"
    )
