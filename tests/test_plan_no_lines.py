"""Active care plans that generate no visits."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_no_lines
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(database: Database) -> None:
    """One active plan for the seeded client, with no lines."""
    plan_store.insert_plan(
        database,
        plan_store.plan_to_record(
            {
                "id": "pln_empty",
                "client_id": CLIENT_ID,
                "version": 2,
                "starts_on": "2026-01-01",
                "ends_on": None,
                "state": "active",
                "review_due_on": None,
                "created_at": "2026-01-01T09:00:00+00:00",
                "created_by": "manager",
            }
        ),
    )


def a_line(database: Database) -> None:
    """One weekly visit line on that plan."""
    plan_store.insert_plan_visit(
        database,
        plan_store.plan_visit_to_record(
            {
                "id": "plv_one",
                "care_plan_id": "pln_empty",
                "weekday": 0,
                "window_start_minute": 540,
                "window_end_minute": 600,
                "duration_minutes": 60,
                "task": "personal care",
                "required_skill": None,
            }
        ),
    )


def test_a_plan_with_no_lines_is_listed(database: Database, seeded: None) -> None:
    a_plan(database)

    report = plan_no_lines.plan_no_lines(database)

    assert report.plans == 1
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.rows[0].version == 2


def test_a_plan_with_a_line_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database)
    a_line(database)

    assert plan_no_lines.plan_no_lines(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "plan-no-lines")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-no-lines", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "plan_id,client_reference,client_name,starts_on,version"
