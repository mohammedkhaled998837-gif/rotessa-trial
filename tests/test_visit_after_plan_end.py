"""Visits dated after the client's plan ended."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_after_plan_end
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState, VisitState
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_plan(database: Database, *, ends_on: date | None) -> None:
    """A plan for the seeded client that ends on a given day."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="cp_1",
            client_id=CLIENT_ID,
            version=3,
            state=PlanState.ACTIVE,
            starts_on=date(2025, 12, 1),
            ends_on=ends_on,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def a_visit(database: Database, *, visit_id: str, visit_date: date) -> None:
    """One visit for the seeded client."""
    visit_store.insert(
        database,
        Visit(
            id=visit_id,
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=visit_date,
            window_start_minute=9 * 60,
            window_end_minute=10 * 60,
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


def test_a_visit_after_the_plan_ended_is_listed(database: Database, seeded: None) -> None:
    a_plan(database, ends_on=date(2026, 1, 10))
    a_visit(database, visit_id="vis_1", visit_date=date(2026, 1, 20))

    report = visit_after_plan_end.visit_after_plan_end(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_1"]
    assert report.rows[0].days_after == 10
    assert report.rows[0].plan_version == 3


def test_a_visit_inside_the_plan_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, ends_on=date(2026, 1, 25))
    a_visit(database, visit_id="vis_2", visit_date=date(2026, 1, 20))

    assert visit_after_plan_end.visit_after_plan_end(database, **WINDOW).rows == ()


def test_an_open_plan_never_ends(database: Database, seeded: None) -> None:
    a_plan(database, ends_on=None)
    a_visit(database, visit_id="vis_3", visit_date=date(2026, 1, 20))

    assert visit_after_plan_end.visit_after_plan_end(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_after_plan_end.visit_after_plan_end(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "visit-after-plan-end", "--from", "2026-01-01", "--to", "2026-01-31"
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
        "visit-after-plan-end",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,client_reference,visit_date,plan_version,plan_ends_on,minutes"
    )
