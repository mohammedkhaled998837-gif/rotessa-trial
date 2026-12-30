"""How late a care plan review actually happened.

A review is counted when the plan that replaced it started, so the lag is the days between
the review date and the day somebody decided what the client needs now.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import review_lag
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(
    database: Database,
    *,
    version: int,
    starts_on: date,
    review_due_on: date | None,
    state: PlanState = PlanState.ACTIVE,
) -> None:
    """One version of the client's care plan."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id=f"plan_{version}",
            client_id=CLIENT_ID,
            version=version,
            state=state,
            starts_on=starts_on,
            ends_on=None,
            review_due_on=review_due_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_late_review_counts_the_days(database: Database, seeded: None) -> None:
    a_plan(
        database,
        version=1,
        starts_on=date(2026, 1, 1),
        review_due_on=date(2026, 3, 1),
        state=PlanState.SUPERSEDED,
    )
    a_plan(database, version=2, starts_on=date(2026, 3, 15), review_due_on=date(2026, 6, 15))

    report = review_lag.review_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.reviews[0]
    assert row.days_late == 14
    assert report.late == 1
    assert report.average_days == 14


def test_a_review_on_time_reads_as_zero(database: Database, seeded: None) -> None:
    a_plan(
        database,
        version=1,
        starts_on=date(2026, 1, 1),
        review_due_on=date(2026, 3, 10),
        state=PlanState.SUPERSEDED,
    )
    a_plan(database, version=2, starts_on=date(2026, 3, 10), review_due_on=date(2026, 6, 10))

    report = review_lag.review_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.reviews[0].days_late == 0
    assert report.late == 0


def test_a_plan_with_no_review_date_gives_no_lag(database: Database, seeded: None) -> None:
    a_plan(
        database,
        version=1,
        starts_on=date(2026, 1, 1),
        review_due_on=None,
        state=PlanState.SUPERSEDED,
    )
    a_plan(database, version=2, starts_on=date(2026, 3, 15), review_due_on=None)

    report = review_lag.review_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.reviews == ()


def test_a_plan_nobody_rewrote_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, version=1, starts_on=date(2026, 1, 1), review_due_on=date(2026, 3, 1))

    report = review_lag.review_lag(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.reviews == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        review_lag.review_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "review-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "review-lag", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,name,review_due,reviewed_on,days_late"]
