"""Care plans that end before they start."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_ends_early
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_plan(database: Database, *, plan_id: str, starts_on: date, ends_on: date | None) -> None:
    """One plan for the seeded client, covering whatever days it is given."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id=plan_id,
            client_id=CLIENT_ID,
            version=2,
            state=PlanState.ACTIVE,
            starts_on=starts_on,
            ends_on=ends_on,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_plan_that_ends_before_it_starts_is_listed(database: Database, seeded: None) -> None:
    a_plan(database, plan_id="plan_a", starts_on=date(2026, 3, 10), ends_on=date(2026, 3, 4))

    report = plan_ends_early.plan_ends_early(database, **WINDOW)

    assert [row.plan_id for row in report.rows] == ["plan_a"]
    assert report.rows[0].days_short == 6


def test_a_plan_that_ends_on_its_first_day_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, plan_id="plan_b", starts_on=date(2026, 3, 10), ends_on=date(2026, 3, 10))

    assert plan_ends_early.plan_ends_early(database, **WINDOW).rows == ()


def test_an_open_plan_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, plan_id="plan_c", starts_on=date(2026, 3, 10), ends_on=None)

    assert plan_ends_early.plan_ends_early(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(capsys, "report", "plan-ends-early", "--from", "2026-03-01", "--to", "2026-03-31"),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "plan-ends-early", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("plan_id,client_reference,version,starts_on,ends_on,days_short")
