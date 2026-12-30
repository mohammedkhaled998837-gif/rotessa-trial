"""Plans that come due for review before they start."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_review_before_start
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(
    database: Database, *, plan_id: str, starts_on: date, review_due_on: date | None
) -> None:
    """One plan with whatever review date it was given."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id=plan_id,
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=starts_on,
            ends_on=None,
            review_due_on=review_due_on,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_review_before_the_start_is_listed(database: Database, seeded: None) -> None:
    a_plan(
        database,
        plan_id="cp_1",
        starts_on=date(2026, 2, 1),
        review_due_on=date(2026, 1, 20),
    )

    report = plan_review_before_start.plan_review_before_start(database)

    assert [row.plan_id for row in report.rows] == ["cp_1"]
    assert report.rows[0].days_early == 12


def test_a_review_after_the_start_is_left_out(database: Database, seeded: None) -> None:
    a_plan(
        database,
        plan_id="cp_2",
        starts_on=date(2026, 2, 1),
        review_due_on=date(2026, 5, 1),
    )

    assert plan_review_before_start.plan_review_before_start(database).rows == ()


def test_a_plan_with_no_review_date_is_not_read(database: Database, seeded: None) -> None:
    a_plan(database, plan_id="cp_3", starts_on=date(2026, 2, 1), review_due_on=None)

    assert plan_review_before_start.plan_review_before_start(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "plan-review-before-start"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-review-before-start", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "plan_id,client_reference,version,starts_on,review_due_on,days_early"
    )
