"""Visits that began before their window opened.

A visit counts when a start was recorded before the window opened and the visit was not missed
or cancelled, because those are already in the missed report.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import early_start
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(
    database: Database,
    *,
    visit_id: str,
    on: date,
    started: datetime | None,
    window_start: int = 540,
    state: VisitState = VisitState.COMPLETED,
) -> None:
    """One visit for the seeded client with a recorded start."""
    visit_store.insert(
        database,
        visit_store.to_record(
            {
                "id": visit_id,
                "client_id": CLIENT_ID,
                "plan_visit_id": None,
                "carer_id": None,
                "visit_date": on.isoformat(),
                "window_start_minute": window_start,
                "window_end_minute": window_start + 60,
                "duration_minutes": 60,
                "task": "personal care",
                "required_skill": None,
                "state": str(state),
                "started_at": None if started is None else started.isoformat(),
                "completed_at": None if started is None else started.isoformat(),
                "minutes_delivered": None if started is None else 60,
                "outcome_note": None,
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def test_a_visit_started_before_the_window_is_listed(database: Database, seeded: None) -> None:
    a_visit(
        database,
        visit_id="vis_early",
        on=date(2026, 1, 5),
        started=datetime(2026, 1, 5, 8, 40, tzinfo=timezone.utc),
    )
    a_visit(
        database,
        visit_id="vis_inside",
        on=date(2026, 1, 6),
        started=datetime(2026, 1, 6, 9, 5, tzinfo=timezone.utc),
    )

    rows = early_start.early_starts(database, **WINDOW)

    assert [row.visit_id for row in rows] == ["vis_early"]
    assert rows[0].early_minutes == 20
    assert rows[0].started_at_minute == 520


def test_a_missed_visit_is_left_out(database: Database, seeded: None) -> None:
    a_visit(
        database,
        visit_id="vis_missed",
        on=date(2026, 1, 7),
        started=datetime(2026, 1, 7, 8, 0, tzinfo=timezone.utc),
        state=VisitState.MISSED,
    )

    assert early_start.early_starts(database, **WINDOW) == []


def test_the_most_early_comes_first(database: Database, seeded: None) -> None:
    a_visit(
        database,
        visit_id="vis_a",
        on=date(2026, 1, 5),
        started=datetime(2026, 1, 5, 8, 50, tzinfo=timezone.utc),
    )
    a_visit(
        database,
        visit_id="vis_b",
        on=date(2026, 1, 6),
        started=datetime(2026, 1, 6, 8, 10, tzinfo=timezone.utc),
    )

    rows = early_start.early_starts(database, **WINDOW)

    assert [row.visit_id for row in rows] == ["vis_b", "vis_a"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        early_start.early_starts(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "early-start", "--from", "2026-01-01", "--to", "2026-01-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "early-start", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,client_reference,carer_reference,visit_date,window,started_at_minute,early_minutes"
    )
