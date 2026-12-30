"""How long a client waits between the plan starting and the first visit.

The wait is counted from the plan's start date, so a visit before the plan began does not
count as onboarding, and a client nobody has been to yet is still waiting.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import onboarding_wait
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(database: Database, *, starts_on: date) -> None:
    """An active plan for the seeded client."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="plan_1",
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=starts_on,
            ends_on=None,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_wait_is_counted_from_the_plan_start(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 2))
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 5))

    rows = onboarding_wait.onboarding_wait(database, as_of=date(2026, 3, 16))

    assert [(row.client_reference, row.waiting_days) for row in rows] == [("CLI-0001", 3)]


def test_a_client_nobody_has_been_to_is_still_waiting(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 3, 2))

    rows = onboarding_wait.onboarding_wait(database, as_of=date(2026, 3, 16))

    assert rows[0].still_waiting
    assert rows[0].waiting_days is None


def test_a_visit_before_the_plan_started_is_not_onboarding(
    database: Database, seeded: None
) -> None:
    a_plan(database, starts_on=date(2026, 3, 2))
    a_visit(database, CLOCK.now(), day_on=date(2026, 2, 20))

    rows = onboarding_wait.onboarding_wait(database, as_of=date(2026, 3, 16))

    assert rows[0].still_waiting


def test_a_plan_that_has_not_started_is_left_out(database: Database, seeded: None) -> None:
    a_plan(database, starts_on=date(2026, 4, 6))

    rows = onboarding_wait.onboarding_wait(database, as_of=date(2026, 3, 16))

    assert rows == []


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "onboarding-wait", "--as-of", "2026-03-10")

    assert [(row["client"], row["plan_started"], row["waiting_days"]) for row in rows] == [
        ("CLI-0001", "2026-03-02", None)
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "onboarding-wait", "--as-of", "2026-03-10", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client,name,plan_started,first_visit,waiting_days"
    assert out.splitlines()[1] == "CLI-0001,Ada Mensah,2026-03-02,,"
