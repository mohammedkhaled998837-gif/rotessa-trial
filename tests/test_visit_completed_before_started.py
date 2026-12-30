"""Visits completed before they started."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_completed_before_started
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_visit_row(
    database: Database, *, visit_id: str, started_at: str | None, completed_at: str | None
) -> None:
    """A completed visit written straight to the table with the two timestamps given."""
    database.execute(
        "INSERT INTO visits (id, client_id, plan_visit_id, carer_id, visit_date, "
        "window_start_minute, window_end_minute, duration_minutes, task, required_skill, state, "
        "started_at, completed_at, minutes_delivered, outcome_note, created_at, updated_at) "
        "VALUES (?, 'cli_1', NULL, 'car_1', '2026-03-10', 540, 600, 60, 'personal care', NULL, "
        "'completed', ?, ?, 60, NULL, '2026-03-10T09:00:00Z', '2026-03-10T10:00:00Z')",
        (visit_id, started_at, completed_at),
    )


def test_a_visit_completed_before_it_started_is_listed(database: Database, seeded: None) -> None:
    a_visit_row(
        database,
        visit_id="vis_a",
        started_at="2026-03-10T10:00:00Z",
        completed_at="2026-03-10T09:30:00Z",
    )

    report = visit_completed_before_started.visit_completed_before_started(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_a"]
    assert report.rows[0].minutes_backwards == 30


def test_a_visit_completed_after_it_started_is_left_out(database: Database, seeded: None) -> None:
    a_visit_row(
        database,
        visit_id="vis_b",
        started_at="2026-03-10T09:00:00Z",
        completed_at="2026-03-10T10:00:00Z",
    )

    assert (
        visit_completed_before_started.visit_completed_before_started(database, **WINDOW).rows == ()
    )


def test_a_visit_never_started_is_left_out(database: Database, seeded: None) -> None:
    a_visit_row(database, visit_id="vis_c", started_at=None, completed_at="2026-03-10T10:00:00Z")

    assert (
        visit_completed_before_started.visit_completed_before_started(database, **WINDOW).rows == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-completed-before-started",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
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
        "visit-completed-before-started",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("visit_id,client_reference,visit_date,started_at,completed_at")
