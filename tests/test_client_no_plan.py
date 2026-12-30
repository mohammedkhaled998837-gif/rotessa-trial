"""Active clients with no care plan behind their visits."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_no_plan
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def test_an_active_client_with_no_plan_is_listed(database: Database, seeded: None) -> None:
    report = client_no_plan.client_no_plan(database, as_of=date(2026, 3, 16))

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].funder_reference == "FUN-001"


def test_a_client_with_an_active_plan_is_left_out(database: Database, seeded: None) -> None:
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
                "review_due_on": None,
                "created_at": "2026-01-01T09:00:00+00:00",
                "created_by": "manager",
            }
        ),
    )

    assert client_no_plan.client_no_plan(database, as_of=date(2026, 3, 16)).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-no-plan", "--from", "2026-01-01", "--to", "2026-01-31")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-no-plan", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,client_name,funder_reference,last_visit_on"
