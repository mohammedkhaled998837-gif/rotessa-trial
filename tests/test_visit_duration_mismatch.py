"""Visits whose minutes are not the length of their own window."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_duration_mismatch
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(
    database: Database,
    *,
    visit_id: str,
    start_minute: int = 9 * 60,
    end_minute: int = 10 * 60,
    minutes: int = 60,
    state: VisitState = VisitState.ASSIGNED,
) -> None:
    """One visit whose minutes and window may disagree."""
    visit_store.insert(
        database,
        Visit(
            id=visit_id,
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=date(2026, 1, 7),
            window_start_minute=start_minute,
            window_end_minute=end_minute,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=state,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_an_hour_booked_into_half_an_hour_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_1", end_minute=9 * 60 + 30, minutes=60)

    report = visit_duration_mismatch.visit_duration_mismatch(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_1"]
    assert report.rows[0].window_minutes == 30
    assert report.rows[0].difference == 30


def test_a_visit_that_matches_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_2")

    assert visit_duration_mismatch.visit_duration_mismatch(database, **WINDOW).rows == ()


def test_a_cancelled_visit_is_not_read(database: Database, seeded: None) -> None:
    a_visit(
        database,
        visit_id="vis_3",
        end_minute=9 * 60 + 30,
        minutes=60,
        state=VisitState.CANCELLED,
    )

    assert visit_duration_mismatch.visit_duration_mismatch(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_duration_mismatch.visit_duration_mismatch(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-duration-mismatch",
            "--from",
            "2026-01-01",
            "--to",
            "2026-01-31",
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visit-duration-mismatch",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,client_reference,visit_date,start,end,minutes,window_minutes"
    )
