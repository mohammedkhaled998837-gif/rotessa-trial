"""Visits that fall inside a pause on the client's care."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_during_pause
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import pauses as pause_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import ClientPause, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window, a_visit_written_before_the_pause_guard

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_pause(database: Database) -> None:
    """A pause on the client's care, recorded before anything was booked."""
    pause_store.insert(
        database,
        ClientPause(
            id="pau_1",
            client_id=CLIENT_ID,
            starts_on=date(2026, 1, 5),
            ends_on=date(2026, 1, 12),
            reason="in hospital for a hip",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_visit_booked_inside_a_pause_is_listed(database: Database, seeded: None) -> None:
    a_pause(database)
    a_visit_written_before_the_pause_guard(database, CLOCK.now(), day_on=date(2026, 1, 7))

    report = visit_during_pause.visit_during_pause(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_legacy_2026-01-07_planned"]
    assert report.rows[0].reason == "in hospital for a hip"
    assert report.minutes == 60
    assert report.clients == 1


def test_a_visit_outside_the_pause_is_left_out(database: Database, seeded: None) -> None:
    a_pause(database)
    visit_store.insert(
        database,
        Visit(
            id="vis_after",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=date(2026, 1, 14),
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.ASSIGNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )

    assert visit_during_pause.visit_during_pause(database, **WINDOW).rows == ()


def test_a_cancelled_visit_is_not_counted(database: Database, seeded: None) -> None:
    a_pause(database)
    a_visit_written_before_the_pause_guard(
        database, CLOCK.now(), day_on=date(2026, 1, 7), state=VisitState.CANCELLED
    )

    assert visit_during_pause.visit_during_pause(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_during_pause.visit_during_pause(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "visit-during-pause", "--from", "2026-01-01", "--to", "2026-01-31"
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
        "visit-during-pause",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,client_reference,visit_date,pause_start,pause_end,reason"
    )
