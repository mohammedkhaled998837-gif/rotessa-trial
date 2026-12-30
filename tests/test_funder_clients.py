"""How many clients each contract carries, and what each of them is worth.

The value is the plan as written at the contract's rate, and a contract with clients but nothing
planned keeps its row: that is a finding rather than a gap in the report.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_clients
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 3, 31)


def a_plan(database: Database, *, minutes: int) -> None:
    """One active plan asking for a number of minutes a week."""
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
            review_due_on=None,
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


def test_the_contract_carries_its_clients_and_their_week(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600)

    report = funder_clients.funder_clients(database, as_of=AS_OF)

    row = report.rows[0]
    assert row.clients == 1
    assert row.weekly_minutes == 600
    assert row.weekly_value_cents == 24_000
    assert row.average_weekly_value_cents == 24_000
    assert report.clients == 1


def test_a_contract_with_nothing_planned_keeps_its_row(database: Database, seeded: None) -> None:
    report = funder_clients.funder_clients(database, as_of=AS_OF)

    assert report.rows[0].clients == 1
    assert report.rows[0].weekly_value_cents == 0
    assert report.rows[0].average_weekly_value_cents == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "funder-clients", "--as-of", "2026-03-31")

    assert [row["funder_reference"] for row in rows] == ["FUN-001"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "funder-clients", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,funder_name,clients,weekly_minutes,weekly_value_cents,"
        "average_weekly_value_cents"
    )
