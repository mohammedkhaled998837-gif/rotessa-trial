"""What care the agency won in the window.

A plan that starts is either a new client or a rewritten version of one it already had, and only the
first is business.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import new_business
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 2, 1), "end": date(2026, 3, 31)}


def a_plan(
    database: Database, *, version: int = 1, starts_on: date = date(2026, 2, 10), minutes: int = 600
) -> None:
    """One plan version starting on a day."""
    now = CLOCK.now()
    plan_store.insert_plan(
        database,
        CarePlan(
            id=f"plan_{version}",
            client_id=CLIENT_ID,
            version=version,
            state=PlanState.ACTIVE if version == 1 else PlanState.SUPERSEDED,
            starts_on=starts_on,
            ends_on=None,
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


def test_a_first_plan_is_a_client_won(database: Database, seeded: None) -> None:
    a_plan(database)

    report = new_business.new_business(database, **WINDOW)

    assert report.clients == 1
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.rows[0].weekly_minutes == 600
    assert report.rows[0].weekly_value_cents == 24_000
    assert report.rewrites == 0


def test_a_rewritten_plan_is_not_business(database: Database, seeded: None) -> None:
    a_plan(database, version=1, starts_on=date(2026, 1, 5), minutes=300)
    a_plan(database, version=2, starts_on=date(2026, 2, 10), minutes=600)

    report = new_business.new_business(database, **WINDOW)

    assert report.clients == 0
    assert report.rewrites == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        new_business.new_business(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "new-business", "--from", "2026-02-01", "--to", "2026-03-31")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "new-business", "--from", "2026-02-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,funder_reference,starts_on,weekly_minutes,weekly_value_cents"
    )
