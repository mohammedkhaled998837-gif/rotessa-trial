"""Care that ends in the window, and the billing that goes with it.

The end date lives on the plan and the week lives in its visit lines, so the two are read
together and priced at the rate the client's contract pays.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_endings
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 4, 1), "end": date(2026, 6, 30)}


def a_plan(
    database: Database,
    *,
    minutes: int = 600,
    ends_on: date | None = date(2026, 5, 31),
    version: int = 1,
) -> None:
    """One plan version with a week of care and, unless it is open, a day it ends."""
    now = CLOCK.now()
    plan_store.insert_plan(
        database,
        CarePlan(
            id=f"plan_{version}",
            client_id=CLIENT_ID,
            version=version,
            state=PlanState.ACTIVE,
            starts_on=date(2026, 1, 5),
            ends_on=ends_on,
            review_due_on=None,
            created_at=now,
            created_by="manager",
        ),
    )
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id=f"pv_{version}",
            care_plan_id=f"plan_{version}",
            weekday=0,
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            required_skill=None,
            task="personal care",
        ),
    )


def test_a_plan_that_ends_is_priced_at_its_contract_rate(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600)

    report = plan_endings.plan_endings(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.rows[0].ends_on == date(2026, 5, 31)
    assert report.rows[0].weekly_minutes == 600
    assert report.rows[0].weekly_value_cents == 24_000
    assert report.weekly_value_cents == 24_000


def test_a_plan_that_ends_after_the_window_is_not_listed(database: Database, seeded: None) -> None:
    a_plan(database, ends_on=date(2026, 8, 31))

    assert plan_endings.plan_endings(database, **WINDOW).rows == ()


def test_a_plan_with_no_end_date_is_not_listed(database: Database, seeded: None) -> None:
    a_plan(database, ends_on=None)

    assert plan_endings.plan_endings(database, **WINDOW).rows == ()


def test_the_soonest_ending_comes_first(database: Database, seeded: None) -> None:
    a_plan(database, minutes=600, ends_on=date(2026, 6, 30), version=2)
    a_plan(database, minutes=300, ends_on=date(2026, 4, 15), version=3)

    report = plan_endings.plan_endings(database, **WINDOW)

    assert [row.ends_on for row in report.rows] == [date(2026, 4, 15), date(2026, 6, 30)]
    assert report.weekly_minutes == 900
    assert report.weekly_value_cents == 36_000
    assert report.clients == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        plan_endings.plan_endings(database, start=date(2026, 7, 1), end=date(2026, 6, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "plan-endings", "--from", "2026-04-01", "--to", "2026-06-30")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "plan-endings", "--from", "2026-04-01", "--to", "2026-06-30", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,version,ends_on,weekly_minutes,weekly_value_cents"
    )
