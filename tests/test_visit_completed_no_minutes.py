"""Completed visits that record no delivered minutes."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_completed_no_minutes
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_visit_without_delivered_minutes(database: Database) -> None:
    """A completed visit whose delivered minutes were never filled in."""
    now = CLOCK.now()
    visit_store.insert(
        database,
        Visit(
            id="vis_never_filled_in",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 10),
            window_start_minute=9 * 60,
            window_end_minute=10 * 60,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=now,
            completed_at=now,
            minutes_delivered=None,
            outcome_note=None,
            created_at=now,
            updated_at=now,
        ),
    )


def test_a_completed_visit_with_no_minutes_is_listed(database: Database, seeded: None) -> None:
    a_visit_without_delivered_minutes(database)

    report = visit_completed_no_minutes.visit_completed_no_minutes(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_never_filled_in"]
    assert report.minutes == 60


def test_a_completed_visit_with_zero_minutes_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 11), minutes=0)

    report = visit_completed_no_minutes.visit_completed_no_minutes(database, **WINDOW)

    assert [row.minutes_booked for row in report.rows] == [60]


def test_a_completed_visit_with_minutes_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 12), minutes=45)

    assert visit_completed_no_minutes.visit_completed_no_minutes(database, **WINDOW).rows == ()


def test_a_visit_not_yet_completed_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 13), state=VisitState.ASSIGNED, minutes=60)

    assert visit_completed_no_minutes.visit_completed_no_minutes(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    payload = json_ok(
        capsys,
        "report",
        "visit-completed-no-minutes",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
    )

    assert isinstance(payload, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visit-completed-no-minutes",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,visit_date,carer_reference,client_reference,minutes_booked"
    )
