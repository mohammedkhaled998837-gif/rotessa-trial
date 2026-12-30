"""Active plans with no review date."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_no_review
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(database: Database, *, review_due_on: str | None) -> None:
    """One active plan for the seeded client."""
    plan_store.insert_plan(
        database,
        plan_store.plan_to_record(
            {
                "id": "pln_one",
                "client_id": CLIENT_ID,
                "version": 1,
                "starts_on": "2026-01-01",
                "ends_on": None,
                "state": "active",
                "review_due_on": review_due_on,
                "created_at": "2026-01-01T09:00:00+00:00",
                "created_by": "manager",
            }
        ),
    )


def test_a_plan_with_no_review_date_is_listed(database: Database, seeded: None) -> None:
    a_plan(database, review_due_on=None)

    report = plan_no_review.plan_no_review(database)

    assert report.plans == 1
    assert report.rows[0].client_reference == "CLI-0001"


def test_a_plan_with_a_review_date_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, review_due_on="2026-06-01")

    assert plan_no_review.plan_no_review(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "plan-no-review")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-no-review", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "plan_id,client_reference,client_name,starts_on,version"
