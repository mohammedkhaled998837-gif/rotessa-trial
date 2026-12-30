"""Notes recorded on a cancelled visit."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_note_on_cancelled_visit
from rotessa.specs.enums import VisitState
from rotessa.store import notes as note_store
from rotessa.store.database import Database
from rotessa.store.records import VisitNote
from tests.cli_harness import json_ok, run, seed
from tests.factories import Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_note(database: Database, *, note_id: str, visit_id: str) -> None:
    """One note on a visit."""
    note_store.insert(
        database,
        VisitNote(
            id=note_id,
            visit_id=visit_id,
            note="client was asleep, left a note",
            recorded_at=CLOCK.now(),
            recorded_by="carer",
        ),
    )


def test_a_note_on_a_cancelled_visit_is_listed(database: Database, seeded: None) -> None:
    visit = a_visit(
        database, CLOCK.now(), day_on=date(2026, 3, 10), state=VisitState.CANCELLED, minutes=60
    )
    a_note(database, note_id="note_a", visit_id=visit.id)

    report = visit_note_on_cancelled_visit.visit_note_on_cancelled_visit(database, **WINDOW)

    assert [row.note_id for row in report.rows] == ["note_a"]
    assert report.visits == 1


def test_a_note_on_a_completed_visit_is_left_out(database: Database, seeded: None) -> None:
    visit = a_visit(
        database, CLOCK.now(), day_on=date(2026, 3, 11), state=VisitState.COMPLETED, minutes=60
    )
    a_note(database, note_id="note_b", visit_id=visit.id)

    assert (
        visit_note_on_cancelled_visit.visit_note_on_cancelled_visit(database, **WINDOW).rows == ()
    )


def test_a_cancelled_visit_with_no_note_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 12), state=VisitState.CANCELLED, minutes=60)

    assert (
        visit_note_on_cancelled_visit.visit_note_on_cancelled_visit(database, **WINDOW).rows == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "visit-note-on-cancelled-visit",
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
        "visit-note-on-cancelled-visit",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("note_id,visit_id,client_reference,visit_date,recorded_at")
