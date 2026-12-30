"""How much of a contract's funded week is unbooked, and what the overrun is worth.

The funded week lives on the contract and the week asked for lives in the plans, so the two are
read against each other rather than against the visits that happened.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import cap_headroom
from rotessa.specs.enums import FunderStatus, PlanState
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, Funder, PlanVisit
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


def a_second_funder(database: Database, *, cap: int | None) -> None:
    """A second contract, with or without a funded week."""
    now = CLOCK.now()
    party_store.insert_funder(
        database,
        Funder(
            id="fun_2",
            reference="FUN-002",
            name="Housing Trust",
            hourly_rate_cents=2_400,
            funded_minutes_per_week=cap,
            payment_terms_days=14,
            status=FunderStatus.ACTIVE,
            arrears_limit_cents=0,
            retained_bp=0,
            created_at=now,
            updated_at=now,
        ),
    )


def test_a_week_inside_the_cap_leaves_the_rest_unbooked(database: Database, seeded: None) -> None:
    a_plan(database, minutes=300)

    report = cap_headroom.cap_headroom(database, as_of=AS_OF)

    row = report.rows[0]
    assert row.planned_minutes_per_week == 300
    assert row.headroom_minutes == 300
    assert row.headroom_cents == 12_000
    assert report.headroom_cents == 12_000
    assert report.over_minutes == 0


def test_a_plan_past_the_cap_is_an_overrun(database: Database, seeded: None) -> None:
    a_plan(database, minutes=720)

    report = cap_headroom.cap_headroom(database, as_of=AS_OF)

    row = report.rows[0]
    assert row.headroom_minutes == -120
    assert row.over_minutes == 120
    assert row.headroom_cents == -4_800
    assert report.over_minutes == 120
    assert report.overrun_cents == 4_800


def test_a_contract_with_no_funded_week_has_no_headroom(database: Database, seeded: None) -> None:
    a_second_funder(database, cap=None)

    report = cap_headroom.cap_headroom(database, as_of=AS_OF)

    other = next(row for row in report.rows if row.funder_reference == "FUN-002")
    assert other.headroom_minutes is None
    assert other.headroom_cents is None
    assert other.over_minutes == 0


def test_the_contract_over_its_cap_comes_first(database: Database, seeded: None) -> None:
    a_plan(database, minutes=720)
    a_second_funder(database, cap=600)

    report = cap_headroom.cap_headroom(database, as_of=AS_OF)

    assert [row.funder_reference for row in report.rows] == ["FUN-001", "FUN-002"]


def test_a_plan_that_has_ended_asks_for_nothing(database: Database, seeded: None) -> None:
    a_plan(database, minutes=720, state=PlanState.ENDED)

    report = cap_headroom.cap_headroom(database, as_of=AS_OF)

    assert report.rows[0].planned_minutes_per_week == 0
    assert report.rows[0].headroom_minutes == 600


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "cap-headroom", "--as-of", "2026-03-31")

    assert [row["funder_reference"] for row in rows] == ["FUN-001"]
    assert rows[0]["funded_minutes_per_week"] == 120


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "cap-headroom", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,funder_name,clients,funded_minutes_per_week,"
        "planned_minutes_per_week,headroom_minutes,headroom_cents"
    )
