"""What the care behind an overdue plan review is worth.

The value is the plan as written at the contract's rate, and the lateness is counted from the day
the review fell due to the day the report is asked for.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_review_value
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 3, 31)


def a_plan(database: Database, *, minutes: int, review_due_on: date | None) -> None:
    """One active plan with a week of care and a review date."""
    now = CLOCK.now()
    plan_store.insert_plan(
        database,
        CarePlan(
            id="plan_1",
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=date(2026, 1, 5),
            ends_on=None,
            review_due_on=review_due_on,
            created_at=now,
            created_by="manager",
        ),
    )
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id="pv_1",
            care_plan_id="plan_1",
            weekday=0,
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            required_skill=None,
            task="personal care",
        ),
    )


def test_an_overdue_review_carries_its_week_and_its_lateness(
    database: Database, seeded: None
) -> None:
    a_plan(database, minutes=600, review_due_on=date(2026, 3, 1))

    report = plan_review_value.plan_review_value(database, as_of=AS_OF)

    row = report.rows[0]
    assert row.days_late == 30
    assert row.weekly_minutes == 600
    assert row.weekly_value_cents == 24_000
    assert report.weekly_value_cents == 24_000


def test_a_review_that_is_not_due_is_not_in_the_list(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600, review_due_on=date(2026, 6, 1))

    assert plan_review_value.plan_review_value(database, as_of=AS_OF).rows == ()


def test_a_plan_with_no_review_date_is_not_in_the_list(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600, review_due_on=None)

    assert plan_review_value.plan_review_value(database, as_of=AS_OF).rows == ()


def test_the_latest_review_comes_first(database: Database, seeded: None) -> None:
    a_plan(database, minutes=300, review_due_on=date(2026, 3, 20))

    report = plan_review_value.plan_review_value(database, as_of=AS_OF)

    assert report.rows[0].days_late == 11


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "plan-review-value", "--as-of", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-review-value", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,version,review_due_on,days_late,weekly_minutes,"
        "weekly_value_cents"
    )
