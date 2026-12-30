"""Visits that were put on the rota twice."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_duplicate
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
    start_minute: int = 8 * 60,
    state: VisitState = VisitState.ASSIGNED,
) -> None:
    """One visit for the seeded client on the same morning."""
    visit_store.insert(
        database,
        Visit(
            id=visit_id,
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=date(2026, 1, 7),
            window_start_minute=start_minute,
            window_end_minute=start_minute + 60,
            duration_minutes=60,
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


def test_two_visits_at_the_same_time_are_listed(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_a")
    a_visit(database, visit_id="vis_b")

    report = visit_duplicate.visit_duplicate(database, **WINDOW)

    assert report.groups == 1
    assert report.rows[0].client_reference == "CLI-0001"
    assert report.rows[0].visits == 2
    assert report.extra_visits == 1
    assert report.minutes == 120


def test_two_visits_at_different_times_are_not_a_duplicate(
    database: Database, seeded: None
) -> None:
    a_visit(database, visit_id="vis_c", start_minute=8 * 60)
    a_visit(database, visit_id="vis_d", start_minute=13 * 60)

    assert visit_duplicate.visit_duplicate(database, **WINDOW).rows == ()


def test_a_cancelled_visit_does_not_make_a_duplicate(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_e")
    a_visit(database, visit_id="vis_f", state=VisitState.CANCELLED)

    assert visit_duplicate.visit_duplicate(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_duplicate.visit_duplicate(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "visit-duplicate", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-duplicate", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,visit_date,start,end,visits,minutes"
