"""Visit notes written before the visit started."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_note_before_visit
from rotessa.specs.enums import VisitState
from rotessa.store import notes as note_store
from rotessa.store.database import Database
from rotessa.store.records import VisitNote
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_note(database: Database, *, note_id: str, visit_id: str, recorded_at: datetime) -> None:
    """One note on a visit, written at whatever moment it is given."""
    note_store.insert(
        database,
        VisitNote(
            id=note_id,
            visit_id=visit_id,
            note="all done, had a good morning",
            recorded_at=recorded_at,
            recorded_by="carer",
        ),
    )


def test_a_note_written_before_the_visit_started_is_listed(
    database: Database, seeded: None
) -> None:
    visit = a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 3, 10),
        state=VisitState.COMPLETED,
        minutes=60,
    )
    a_note(
        database,
        note_id="note_a",
        visit_id=visit.id,
        recorded_at=datetime(2026, 3, 16, 8, 0, tzinfo=timezone.utc),
    )

    report = visit_note_before_visit.visit_note_before_visit(database, **WINDOW)

    assert [row.note_id for row in report.rows] == ["note_a"]
    assert report.rows[0].minutes_early == 240


def test_a_note_written_after_the_visit_started_is_left_out(
    database: Database, seeded: None
) -> None:
    visit = a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 3, 11),
        state=VisitState.COMPLETED,
        minutes=60,
    )
    a_note(
        database,
        note_id="note_b",
        visit_id=visit.id,
        recorded_at=datetime(2026, 3, 16, 13, 0, tzinfo=timezone.utc),
    )

    assert visit_note_before_visit.visit_note_before_visit(database, **WINDOW).rows == ()


def test_a_note_on_a_visit_that_never_started_is_left_out(database: Database, seeded: None) -> None:
    visit = a_visit(
        database, CLOCK.now(), day_on=date(2026, 3, 12), state=VisitState.PLANNED, minutes=60
    )
    a_note(
        database,
        note_id="note_c",
        visit_id=visit.id,
        recorded_at=datetime(2026, 3, 12, 6, 0, tzinfo=timezone.utc),
    )

    assert visit_note_before_visit.visit_note_before_visit(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-note-before-visit",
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
        "visit-note-before-visit",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "note_id,visit_id,client_reference,visit_date,recorded_at,started_at"
    )
