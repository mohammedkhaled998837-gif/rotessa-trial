"""Which carers finished visits without writing down what happened.

A visit counts when it was completed in the window and carries no outcome note.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_no_note
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(database: Database, *, suffix: str, on: date, note: str | None) -> None:
    """One completed visit for the seeded carer."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=on,
            window_start_minute=540,
            window_end_minute=600,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=60,
            outcome_note=note,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_completed_visit_with_no_note_is_counted(database: Database, seeded: None) -> None:
    a_visit(database, suffix="a", on=date(2026, 1, 5), note=None)
    a_visit(database, suffix="b", on=date(2026, 1, 6), note="all well")

    report = visit_no_note.visit_no_note(database, **WINDOW)

    assert report.carers == 1
    assert report.without_note == 1
    assert report.rows[0].completed == 2
    assert report.rows[0].share == 0.5


def test_a_carer_who_notes_every_visit_is_not_counted(database: Database, seeded: None) -> None:
    a_visit(database, suffix="c", on=date(2026, 1, 7), note="ate lunch")

    report = visit_no_note.visit_no_note(database, **WINDOW)

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_no_note.visit_no_note(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "visit-no-note", "--from", "2026-01-01", "--to", "2026-01-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-no-note", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "carer_reference,without_note,completed,share"
