"""Visits to planned clients that no plan line asked for."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_without_plan_line
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState, VisitState
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_plan(database: Database, *, state: PlanState = PlanState.ACTIVE) -> None:
    """An active plan for the seeded client."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="cp_1",
            client_id=CLIENT_ID,
            version=1,
            state=state,
            starts_on=date(2025, 12, 1),
            ends_on=None,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def a_visit(database: Database, *, visit_id: str, plan_visit_id: str | None) -> None:
    """One visit, from a plan line or added by hand."""
    visit_store.insert(
        database,
        Visit(
            id=visit_id,
            client_id=CLIENT_ID,
            plan_visit_id=plan_visit_id,
            carer_id=None,
            visit_date=date(2026, 1, 7),
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.ASSIGNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_visit_with_no_plan_line_is_listed(database: Database, seeded: None) -> None:
    a_plan(database)
    a_visit(database, visit_id="vis_hand", plan_visit_id=None)

    report = visit_without_plan_line.visit_without_plan_line(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_hand"]
    assert report.minutes == 60
    assert report.clients == 1


def test_a_visit_from_a_plan_line_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database)
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id="pv_1",
            care_plan_id="cp_1",
            weekday=2,
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
            duration_minutes=60,
            required_skill=None,
            task="personal care",
        ),
    )
    a_visit(database, visit_id="vis_plan", plan_visit_id="pv_1")

    assert visit_without_plan_line.visit_without_plan_line(database, **WINDOW).rows == ()


def test_a_client_with_no_active_plan_is_not_read(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_adhoc", plan_visit_id=None)

    assert visit_without_plan_line.visit_without_plan_line(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_without_plan_line.visit_without_plan_line(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-without-plan-line",
            "--from",
            "2026-01-01",
            "--to",
            "2026-01-31",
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
        "visit-without-plan-line",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "visit_id,client_reference,visit_date,task,minutes,state"
