"""What each client's plan is worth a week.

The minutes come from the active plan and the rate from the contract, so the figure is the week
the agency has agreed to deliver rather than the week it delivered.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_plan_value
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 3, 31)


def a_plan(database: Database, *, minutes: int, state: PlanState = PlanState.ACTIVE) -> None:
    """One plan version asking for a number of minutes a week."""
    now = CLOCK.now()
    plan_store.insert_plan(
        database,
        CarePlan(
            id="plan_1",
            client_id=CLIENT_ID,
            version=1,
            state=state,
            starts_on=date(2026, 1, 5),
            ends_on=date(2026, 3, 20) if state is PlanState.ENDED else None,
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


def test_the_week_is_priced_at_the_contract_rate(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600)

    report = client_plan_value.client_plan_value(database, as_of=AS_OF)

    assert len(report.rows) == 1
    assert report.rows[0].weekly_minutes == 600
    assert report.rows[0].hourly_rate_cents == 2_400
    assert report.rows[0].weekly_value_cents == 24_000
    assert report.weekly_value_cents == 24_000


def test_a_client_with_no_plan_is_not_in_the_book(database: Database, seeded: None) -> None:
    assert client_plan_value.client_plan_value(database, as_of=AS_OF).rows == ()


def test_a_plan_that_has_ended_is_not_worth_a_week(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600, state=PlanState.ENDED)

    assert client_plan_value.client_plan_value(database, as_of=AS_OF).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-plan-value", "--as-of", "2026-03-31")

    assert [row["client_reference"] for row in rows] == ["CLI-0001"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "client-plan-value", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,funder_reference,weekly_minutes,"
        "hourly_rate_cents,weekly_value_cents"
    )
